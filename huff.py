#!/usr/bin/env python3
"""Huffman file compressor (HUF1 format).

Usage:
    python huff.py compress   INPUT  ARCHIVE
    python huff.py decompress ARCHIVE OUTPUT
"""

import heapq
import os
import sys

SIGNATURE = b"HUF1\n"
MAX_DIGITS = 20  # longest decimal number accepted in a header


class HuffmanError(Exception):
    """The archive is damaged or the request cannot be carried out."""


class Node:
    """A tree node. Leaves have a byte value; internal nodes have children."""

    __slots__ = ("freq", "min_byte", "byte", "left", "right")

    def __init__(self, freq, min_byte, byte=None, left=None, right=None):
        self.freq = freq
        self.min_byte = min_byte  # smallest byte value among descendant leaves
        self.byte = byte
        self.left = left
        self.right = right

    def is_leaf(self):
        return self.left is None


# ---------------------------------------------------------------- the tree

def count_bytes(data):
    """Return a list of 256 frequencies, indexed by byte value."""
    counts = [0] * 256
    for value in data:
        counts[value] += 1
    return counts


def build_tree(counts):
    """Build the Huffman tree and return its root (None for empty input).

    Heap entries are (frequency, smallest byte, node). Subtrees in the heap
    never share a leaf, so the smallest byte settles every frequency tie and
    two Node objects are never compared.
    """
    heap = [(freq, value, Node(freq, value, byte=value))
            for value, freq in enumerate(counts) if freq > 0]
    if not heap:
        return None
    heapq.heapify(heap)
    while len(heap) > 1:
        left = heapq.heappop(heap)[2]    # first removed becomes the left child
        right = heapq.heappop(heap)[2]   # second removed becomes the right child
        parent = Node(left.freq + right.freq,
                      min(left.min_byte, right.min_byte),
                      left=left, right=right)
        heapq.heappush(heap, (parent.freq, parent.min_byte, parent))
    return heap[0][2]


def make_codes(root):
    """Traverse the tree; return {byte value: (code as int, length in bits)}."""
    codes = {}
    stack = [(root, 0, 0)] if root else []
    while stack:
        node, code, length = stack.pop()
        if node.is_leaf():
            codes[node.byte] = (code, length)
        else:
            stack.append((node.left, code << 1, length + 1))         # append 0
            stack.append((node.right, (code << 1) | 1, length + 1))  # append 1
    return codes


# ------------------------------------------------------------- compression

def pack_bits(data, codes):
    """Encode data and pack the bits, most significant bit first."""
    out = bytearray()
    buffer = 0  # bits waiting to be written
    size = 0    # how many bits are waiting
    for value in data:
        code, length = codes[value]
        buffer = (buffer << length) | code
        size += length
        while size >= 8:
            size -= 8
            out.append(buffer >> size)
            buffer &= (1 << size) - 1
    if size:
        out.append(buffer << (8 - size))  # zero padding in the low bits
    return bytes(out)


def compress(data):
    """Return the complete archive for data."""
    counts = count_bytes(data)
    table = [(value, freq) for value, freq in enumerate(counts) if freq > 0]
    header = SIGNATURE + b"%d\n" % len(table)
    header += b"".join(b"%d %d\n" % entry for entry in table)
    if len(table) < 2:
        return header  # empty input or one distinct byte: no payload
    return header + pack_bits(data, make_codes(build_tree(counts)))


# ----------------------------------------------------------- decompression

def parse_number(text, what):
    """Parse a plain decimal number without signs, spaces or leading zeros."""
    if (not text.isdigit() or len(text) > MAX_DIGITS
            or (len(text) > 1 and text.startswith(b"0"))):
        raise HuffmanError("invalid header: bad " + what)
    return int(text)


def read_line(archive, pos, what):
    """Return (line without its line feed, position after the line feed)."""
    end = archive.find(b"\n", pos)
    if end < 0:
        raise HuffmanError("invalid header: missing " + what)
    return archive[pos:end], end + 1


def parse_header(archive):
    """Validate the header; return (256 frequencies, payload position)."""
    if not archive.startswith(SIGNATURE):
        raise HuffmanError("invalid signature: this is not a HUF1 archive")
    line, pos = read_line(archive, len(SIGNATURE), "distinct byte count")
    distinct = parse_number(line, "distinct byte count")
    if distinct > 256:
        raise HuffmanError("invalid header: distinct byte count exceeds 256")

    counts = [0] * 256
    previous = -1
    for index in range(1, distinct + 1):
        what = "table entry %d of %d" % (index, distinct)
        line, pos = read_line(archive, pos, what)
        fields = line.split(b" ")
        if len(fields) != 2:
            raise HuffmanError("invalid header: missing or malformed " + what)
        value = parse_number(fields[0], what)
        freq = parse_number(fields[1], what)
        if value > 255 or value <= previous or freq == 0:
            raise HuffmanError("invalid header: bad " + what)
        counts[value] = freq
        previous = value
    return counts, pos


def unpack_bits(root, payload):
    """Follow one edge per bit until root.freq bytes have been decoded."""
    out = bytearray()
    remaining = root.freq
    node = root
    for position, packed in enumerate(payload):
        for shift in range(7, -1, -1):
            node = node.right if (packed >> shift) & 1 else node.left
            if node.is_leaf():
                out.append(node.byte)
                node = root
                remaining -= 1
                if remaining == 0:
                    if packed & ((1 << shift) - 1):
                        raise HuffmanError("damaged payload: nonzero padding")
                    if position != len(payload) - 1:
                        raise HuffmanError("damaged payload: extra data")
                    return bytes(out)
    raise HuffmanError("damaged payload: it ends before all bytes are decoded")


def decompress(archive):
    """Return the original data, or raise HuffmanError if damaged."""
    counts, pos = parse_header(archive)
    root = build_tree(counts)
    payload = archive[pos:]
    if root is None or root.is_leaf():
        if payload:
            raise HuffmanError("damaged archive: unexpected payload")
        return b"" if root is None else bytes([root.byte]) * root.freq
    return unpack_bits(root, payload)


# ------------------------------------------------------------ command line

def read_file(path):
    with open(path, "rb") as file:
        return file.read()


def write_file(path, data):
    with open(path, "wb") as file:
        file.write(data)


def percentage_saved(original, archive):
    if original == 0:
        return "N/A"
    return "%.2f%%" % (100 * (1 - archive / original))


def main(args):
    if len(args) != 3 or args[0] not in ("compress", "decompress"):
        print(__doc__.strip(), file=sys.stderr)
        return 2
    command, source, target = args
    try:
        if os.path.exists(target) and os.path.samefile(source, target):
            raise HuffmanError("input and output must be different files")
        data = read_file(source)
        # The whole result is ready before the output file is opened, so a
        # damaged archive never leaves a partial restoration behind.
        if command == "compress":
            result = compress(data)
            write_file(target, result)
            print("Original size: %d bytes" % len(data))
            print("Archive size: %d bytes" % len(result))
            print("Percentage saved: " + percentage_saved(len(data), len(result)))
        else:
            result = decompress(data)
            write_file(target, result)
            print("Restored size: %d bytes" % len(result))
    except (HuffmanError, OSError) as error:
        print("Error: %s" % error, file=sys.stderr)
        return 1
    except (MemoryError, OverflowError):
        print("Error: the data is too large for available memory", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
