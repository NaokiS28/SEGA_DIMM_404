#!/usr/bin/env python3
"""Read the files in a plain (decrypted) Chihiro image.

usage: fatx.py IMAGE [FOLDER]

Lists the files. With FOLDER it also copies them out to there.
build.py uses this file too.

A Chihiro image is an Xbox FATX volume:

  0x0000   header: "FATX", ..., sectors per cluster, first cluster of the root folder
  0x1000   file allocation table (FAT): for each cluster, the number of the next one
  then     the data, in clusters. The first one is number 1
"""

import os
import struct
import sys

SECTOR = 512
FAT_START = 0x1000

# The FAT is sized for the DIMM's memory (less 16 MB), not for the file. So it is
# 0x10000 bytes in an image for 512 MB and 0x20000 in one for 1 GB.
FAT_SIZES = (0x4000, 0x8000, 0x10000, 0x20000, 0x40000)

# A folder entry is 64 bytes
ENTRY_SIZE = 64
ENTRY_NAME_LENGTH = 0  # or one of the ENTRY_ values below
ENTRY_ATTRIBUTES = 1
ENTRY_NAME = 2
ENTRY_FIRST_CLUSTER = 44
ENTRY_FILE_SIZE = 48
ENTRY_UNUSED = (0x00, 0xFF)  # no more entries after this one
ENTRY_DELETED = 0xE5
ATTRIBUTE_FOLDER = 0x10


class File:
    """A file or folder in the image.

    path      with / between folders, and at the end if it is a folder
    entry     offset of its folder entry in the image
    clusters  offsets of its clusters in the image, or None for a folder
    """

    def __init__(self, path, entry, attributes, clusters, size):
        self.path = path
        self.entry = entry
        self.attributes = attributes
        self.clusters = clusters
        self.size = size


class Volume:
    def __init__(self, image):
        assert image[:4] == b"FATX", "not a plain Chihiro image"
        self.image = image
        sectors_per_cluster, root = struct.unpack_from("<II", image, 8)
        self.cluster_size = sectors_per_cluster * SECTOR
        self.data_start = FAT_START + self._find_fat_size()

        # Small volumes have 2 bytes for each cluster in the FAT, large ones 4
        self.cluster_count = len(image) // self.cluster_size
        if self.cluster_count < 0xFFF0:
            self.fat_format, self.fat_width, self.last_cluster = "<H", 2, 0xFFF0
        else:
            self.fat_format, self.fat_width, self.last_cluster = "<I", 4, 0xFFFFFFF0

        self.files = list(self._walk(root, ""))

    def _find_fat_size(self):
        """The root folder comes right after the FAT, and boot.id is its first file."""
        for size in FAT_SIZES:
            start = FAT_START + size
            if b"boot.id" in self.image[start : start + ENTRY_SIZE]:
                return size
        sys.exit("no boot.id found in the image")

    def _cluster_offsets(self, cluster):
        """Follow a chain through the FAT."""
        offsets = []
        # The count stops a damaged FAT from looping for ever
        while 0 < cluster < self.last_cluster and len(offsets) <= self.cluster_count:
            offsets.append(self.data_start + (cluster - 1) * self.cluster_size)
            position = FAT_START + cluster * self.fat_width
            cluster = struct.unpack_from(self.fat_format, self.image, position)[0]
        return offsets

    def _walk(self, first_cluster, folder):
        """Every file and folder in a folder, and in the folders inside it."""
        image = self.image
        for start in self._cluster_offsets(first_cluster):
            for entry in range(start, start + self.cluster_size, ENTRY_SIZE):
                name_length = image[entry + ENTRY_NAME_LENGTH]
                if name_length in ENTRY_UNUSED:
                    return
                if name_length == ENTRY_DELETED:
                    continue
                name_start = entry + ENTRY_NAME
                name = image[name_start : name_start + name_length].decode("latin1")
                attributes = image[entry + ENTRY_ATTRIBUTES]
                cluster, size = struct.unpack_from(
                    "<II", image, entry + ENTRY_FIRST_CLUSTER
                )
                path = folder + name
                if attributes & ATTRIBUTE_FOLDER:
                    yield File(path + "/", entry, attributes, None, 0)
                    yield from self._walk(cluster, path + "/")
                else:
                    clusters = self._cluster_offsets(cluster)
                    yield File(path, entry, attributes, clusters, size)

    def read(self, file):
        """A file's contents. Empty for a folder."""
        parts = [self.image[c : c + self.cluster_size] for c in file.clusters or []]
        return b"".join(parts)[: file.size]

    def in_one_piece(self, file):
        """True if the clusters follow each other, so the file can be written in place."""
        clusters = file.clusters or []
        return all(b - a == self.cluster_size for a, b in zip(clusters, clusters[1:]))


def extract(volume, file, folder):
    target = os.path.join(folder, file.path.replace("..", "_"))
    if file.clusters is None:
        os.makedirs(target, exist_ok=True)
        return
    os.makedirs(os.path.dirname(target) or ".", exist_ok=True)
    with open(target, "wb") as f:
        f.write(volume.read(file))


def main():
    if len(sys.argv) not in (2, 3):
        sys.exit(__doc__)
    with open(sys.argv[1], "rb") as f:
        volume = Volume(f.read())

    print(
        f"cluster 0x{volume.cluster_size:X} data 0x{volume.data_start:X}"
        f" size 0x{len(volume.image):X}"
    )
    for file in volume.files:
        start = hex(file.clusters[0]) if file.clusters else "-"
        note = "" if volume.in_one_piece(file) else " FRAGMENTED"
        print(
            f"{file.path:<44} dir@{file.entry:06X} attr {file.attributes:02X}"
            f" size {file.size:8d} at {start}{note}"
        )
        if len(sys.argv) == 3:
            extract(volume, file, sys.argv[2])


if __name__ == "__main__":
    main()
