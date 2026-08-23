#!/usr/bin/env python3
"""Extract FiveM vehicle assets recursively from an unencrypted GTA V RPF7."""

from __future__ import annotations

import argparse
import json
import struct
import sys
import zlib
from dataclasses import dataclass
from pathlib import Path

RPF7 = 0x52504637
OPEN = 0x4E45504F
NONE = 0
DIRECTORY_MARKER = 0x7FFFFF00
WANTED = {".yft", ".ytd", ".meta"}
RESOURCE_VERSIONS = {".yft": 162, ".ytd": 13}


@dataclass
class Entry:
    name: str
    kind: str
    offset: int = 0
    compressed_size: int = 0
    uncompressed_size: int = 0
    encrypted: bool = False
    system_flags: int = 0
    graphics_flags: int = 0
    child_index: int = 0
    child_count: int = 0
    path: str = ""


def flag_size(flags: int) -> int:
    counts = (
        ((flags >> 27) & 1) << 0,
        ((flags >> 26) & 1) << 1,
        ((flags >> 25) & 1) << 2,
        ((flags >> 24) & 1) << 3,
        ((flags >> 17) & 0x7F) << 4,
        ((flags >> 11) & 0x3F) << 5,
        ((flags >> 7) & 0xF) << 6,
        ((flags >> 5) & 0x3) << 7,
        ((flags >> 4) & 1) << 8,
    )
    return (0x200 << (flags & 0xF)) * sum(counts)


class RpfReader:
    def __init__(self, source: Path, output: Path):
        self.source = source
        self.output = output
        self.handle = source.open("rb")
        self.extracted: list[dict[str, str]] = []
        self.output_names: set[str] = set()
        self.archives = 0

    def close(self) -> None:
        self.handle.close()

    def read_at(self, offset: int, size: int) -> bytes:
        self.handle.seek(offset)
        data = self.handle.read(size)
        if len(data) != size:
            raise ValueError(f"Leitura incompleta no offset 0x{offset:X}")
        return data

    @staticmethod
    def name_at(names: bytes, offset: int) -> str:
        end = names.find(b"\0", offset)
        if end < 0:
            end = len(names)
        return names[offset:end].decode("utf-8", errors="replace")

    def parse(self, base: int = 0, archive_path: str = "dlc.rpf") -> None:
        version, count, names_length, encryption = struct.unpack(
            "<4I", self.read_at(base, 16)
        )
        if version != RPF7:
            raise ValueError(f"{archive_path}: formato nao e RPF7")
        if encryption not in (NONE, OPEN):
            raise ValueError(
                f"{archive_path}: RPF criptografado (0x{encryption:08X}); "
                "somente DLCs OPEN/NONE sao suportados"
            )

        toc = self.read_at(base + 16, count * 16)
        names = self.read_at(base + 16 + count * 16, names_length)
        entries: list[Entry] = []
        for index in range(count):
            raw = toc[index * 16 : (index + 1) * 16]
            first, second = struct.unpack_from("<II", raw)
            name_offset = first & 0xFFFF
            name = self.name_at(names, name_offset)
            if second == DIRECTORY_MARKER:
                child_index, child_count = struct.unpack_from("<II", raw, 8)
                entry = Entry(name, "directory", child_index=child_index, child_count=child_count)
            elif not second & 0x80000000:
                packed = struct.unpack_from("<Q", raw)[0]
                compressed = (packed >> 16) & 0xFFFFFF
                offset = (packed >> 40) & 0xFFFFFF
                uncompressed, encryption_type = struct.unpack_from("<II", raw, 8)
                entry = Entry(
                    name,
                    "binary",
                    offset=offset,
                    compressed_size=compressed,
                    uncompressed_size=uncompressed,
                    encrypted=encryption_type != 0,
                )
            else:
                compressed = int.from_bytes(raw[2:5], "little")
                offset = int.from_bytes(raw[5:8], "little") & 0x7FFFFF
                system_flags, graphics_flags = struct.unpack_from("<II", raw, 8)
                entry = Entry(
                    name,
                    "resource",
                    offset=offset,
                    compressed_size=compressed,
                    system_flags=system_flags,
                    graphics_flags=graphics_flags,
                )
            entries.append(entry)

        def assign_paths(directory_index: int, parent: str) -> None:
            directory = entries[directory_index]
            start = directory.child_index
            end = start + directory.child_count
            if end > len(entries):
                raise ValueError(f"{archive_path}: indice de diretorio invalido")
            for child_index in range(start, end):
                child = entries[child_index]
                child.path = f"{parent}/{child.name}" if parent else child.name
                if child.kind == "directory":
                    assign_paths(child_index, child.path)

        entries[0].path = archive_path
        assign_paths(0, archive_path)
        self.archives += 1

        for entry in entries:
            if entry.kind not in ("binary", "resource"):
                continue
            absolute = base + entry.offset * 512
            if entry.kind == "binary" and entry.name.lower().endswith(".rpf"):
                self.parse(absolute, entry.path)
                continue
            if Path(entry.name).suffix.lower() not in WANTED:
                continue
            self.extract_entry(entry, absolute)

    def extract_entry(self, entry: Entry, absolute: int) -> None:
        lowered = entry.name.lower()
        if lowered in self.output_names:
            raise ValueError(f"Nome repetido encontrado nos RPFs: {entry.name}")
        self.output_names.add(lowered)

        if entry.kind == "resource":
            size = entry.compressed_size
            # The RPF7 resource size field is only 24 bits wide. A value of
            # 0xFFFFFF is a sentinel: the actual packed size is stored across
            # four bytes in the 16-byte resource header.
            if size == 0xFFFFFF:
                header = self.read_at(absolute, 16)
                size = header[7] | (header[14] << 8) | (header[5] << 16) | (header[2] << 24)
                if size <= 0xFFFFFF:
                    raise ValueError(f"Tamanho estendido inválido: {entry.path}")
            if size == 0:
                size = 16 + flag_size(entry.system_flags) + flag_size(entry.graphics_flags)
            if size < 16:
                raise ValueError(f"Resource RPF inválido: {entry.path}")

            # Inside an RPF, resources begin with a private 16-byte storage
            # header. Loose FiveM/OpenIV files instead need an RSC7 header.
            # Keep the compressed payload and replace that storage header with
            # the public resource header expected by the game loader.
            extension = Path(entry.name).suffix.lower()
            version = RESOURCE_VERSIONS.get(extension)
            if version is None:
                raise ValueError(f"Versão RSC7 desconhecida: {entry.path}")
            header = struct.pack(
                "<4I", 0x37435352, version, entry.system_flags, entry.graphics_flags
            )
            data = header + self.read_at(absolute + 16, size - 16)
        else:
            size = entry.compressed_size or entry.uncompressed_size
            data = self.read_at(absolute, size)
            if entry.encrypted:
                raise ValueError(f"Entrada criptografada nao suportada: {entry.path}")
            if entry.compressed_size:
                data = zlib.decompress(data, -15)

        target = self.output / entry.name
        target.write_bytes(data)
        self.extracted.append({"name": entry.name, "path": entry.path, "kind": entry.kind})


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)

    reader = RpfReader(args.source.resolve(), args.output.resolve())
    try:
        reader.parse(archive_path=args.source.name)
        print(json.dumps({"archives": reader.archives, "files": reader.extracted}))
        return 0
    except Exception as exc:
        print(str(exc), file=sys.stderr)
        return 1
    finally:
        reader.close()


if __name__ == "__main__":
    raise SystemExit(main())
