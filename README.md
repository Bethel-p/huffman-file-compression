# Huffman File Compressor

Compresses a single file with a Huffman binary tree and restores it byte for byte, using the `HUF1` archive format.

## Requirements

Python 3.8 or newer. There is nothing to install or build.

## Run

Use `python3` instead of `python` if that is the command on your system.

```
python huff.py compress notes.txt notes.huf
python huff.py decompress notes.huf restored.txt
```

`compress` prints the original size, archive size and percentage saved. Small files can give a negative percentage because the header is larger than the saving.

Errors are printed to standard error. The exit code is 0 for success, 1 for an error and 2 for incorrect usage.

## Test

```
python run_tests.py
```

This generates all the required test files in `test_files/`, runs each compression and decompression in a separate process, and compares the contents byte by byte.

## Files

| File | Purpose |
|---|---|
| `huff.py` | The compressor and decompressor |
| `run_tests.py` | Generates the test files and runs all required tests |
| `notes.txt` | Sample input for the commands above |
| `REPORT.pdf` | Project report |
| `REPORT.md` | Editable source of the report |
