#!/usr/bin/env python3
"""Build legacy Spreadtrum Android boot images."""

from __future__ import annotations

import argparse
import hashlib
import struct
import sys
from pathlib import Path

BOOT_MAGIC = b"ANDROID!"
SPRD_MAGIC = b"SPRD"

HEADER_KERNEL_SIZE = 8
HEADER_RAMDISK_SIZE = 16
HEADER_SECOND_SIZE = 24
HEADER_PAGE_SIZE = 36
HEADER_DT_SIZE = 40
HEADER_ID = 576


def align(value: int, page_size: int) -> int:
    return (value + page_size - 1) // page_size * page_size


def parse_header(data: bytes, source: str) -> dict:
    if len(data) < 48 or data[:8] != BOOT_MAGIC:
        raise ValueError(f"{source}: invalid Android boot header")

    values = struct.unpack_from("<10I", data, 8)

    (
        kernel_size,
        kernel_addr,
        ramdisk_size,
        ramdisk_addr,
        second_size,
        second_addr,
        tags_addr,
        page_size,
        dt_size,
        os_version,
    ) = values

    if page_size < 512 or page_size & (page_size - 1):
        raise ValueError(f"Unsupported page size: {page_size}")

    if page_size > 1024 * 1024:
        raise ValueError(f"Page size exceeds limit: {page_size}")

    if len(data) < page_size:
        raise ValueError("Incomplete header page")

    if dt_size <= 0:
        raise ValueError("Missing legacy dt_size")

    return {
        "header": bytearray(data[:page_size]),
        "page_size": page_size,
        "kernel_addr": kernel_addr,
        "ramdisk_addr": ramdisk_addr,
        "second_addr": second_addr,
        "tags_addr": tags_addr,
        "os_version": os_version,
        "kernel_size": kernel_size,
        "ramdisk_size": ramdisk_size,
        "second_size": second_size,
        "dt_size": dt_size,
    }


def load_header(path: Path) -> dict:
    data = path.read_bytes()
    info = parse_header(data, str(path))

    if len(data) != info["page_size"]:
        raise ValueError(
            f"Header must contain exactly {info['page_size']} bytes"
        )

    return info


def read_section(
    image: bytes, offset: int, size: int, name: str
) -> bytes:
    end = offset + size

    if offset < 0 or end > len(image):
        raise ValueError(
            f"{name} exceeds image boundaries"
        )

    return image[offset:end]


def load_template(path: Path) -> dict:
    image = path.read_bytes()
    info = parse_header(image, str(path))

    page = info["page_size"]

    kernel_offset = page
    ramdisk_offset = kernel_offset + align(info["kernel_size"], page)
    second_offset = ramdisk_offset + align(info["ramdisk_size"], page)
    dt_offset = second_offset + align(info["second_size"], page)

    info["kernel"] = read_section(
        image, kernel_offset, info["kernel_size"], "kernel"
    )
    info["ramdisk"] = read_section(
        image, ramdisk_offset, info["ramdisk_size"], "ramdisk"
    )
    info["second"] = read_section(
        image, second_offset, info["second_size"], "second"
    )
    info["dt"] = read_section(
        image, dt_offset, info["dt_size"], "dt.img"
    )

    if info["dt"][:4] != SPRD_MAGIC:
        raise ValueError("Template DT image does not contain SPRD magic")

    return info


def sha1_legacy(
    kernel: bytes,
    ramdisk: bytes,
    second: bytes,
    dt: bytes,
) -> bytes:
    digest = hashlib.sha1()

    for blob in (kernel, ramdisk, second, dt):
        digest.update(blob)
        digest.update(struct.pack("<I", len(blob)))

    return digest.digest()


def build_image(
    template: dict,
    kernel: bytes,
    ramdisk: bytes,
    second: bytes,
    dt: bytes,
) -> bytes:

    if not kernel:
        raise ValueError("Kernel cannot be empty")

    if not ramdisk:
        raise ValueError("Ramdisk cannot be empty")

    if not dt or dt[:4] != SPRD_MAGIC:
        raise ValueError("Invalid Spreadtrum DT image")

    page = template["page_size"]
    header = bytearray(template["header"])

    for offset, value, name in (
        (HEADER_KERNEL_SIZE, len(kernel), "kernel_size"),
        (HEADER_RAMDISK_SIZE, len(ramdisk), "ramdisk_size"),
        (HEADER_SECOND_SIZE, len(second), "second_size"),
        (HEADER_DT_SIZE, len(dt), "dt_size"),
    ):
        if value > 0xFFFFFFFF:
            raise ValueError(f"{name} exceeds 32-bit field")

        struct.pack_into("<I", header, offset, value)

    image_id = sha1_legacy(kernel, ramdisk, second, dt)

    header[HEADER_ID:HEADER_ID + 32] = (
        image_id + b"\0" * 12
    )

    output = bytearray(header[:page])

    for blob in (kernel, ramdisk, second, dt):
        output.extend(blob)
        output.extend(
            b"\0" * (align(len(blob), page) - len(blob))
        )

    return bytes(output)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)

    source = parser.add_mutually_exclusive_group(required=True)

    source.add_argument(
        "--header",
        type=Path,
        help="2048-byte stock legacy boot header",
    )

    source.add_argument(
        "--template",
        type=Path,
        help="Complete stock boot image (legacy mode)",
    )

    parser.add_argument("--kernel", required=True, type=Path)
    parser.add_argument("--dt", required=True, type=Path)
    parser.add_argument("--ramdisk", type=Path)
    parser.add_argument("--second", type=Path)
    parser.add_argument("--output", required=True, type=Path)

    parser.add_argument(
        "--partition-size",
        type=int,
        default=36_700_160,
    )

    parser.add_argument(
        "--avb-reserve",
        type=int,
        default=0,
        help="Space reserved for AVB metadata",
    )

    args = parser.parse_args()

    try:
        if args.template:
            template = load_template(args.template)

            kernel = args.kernel.read_bytes()
            ramdisk = (
                args.ramdisk.read_bytes()
                if args.ramdisk else template["ramdisk"]
            )
            second = (
                args.second.read_bytes()
                if args.second else template["second"]
            )

        else:
            template = load_header(args.header)

            if not args.ramdisk:
                raise ValueError(
                    "--ramdisk is required when using --header"
                )

            if template["second_size"] and not args.second:
                raise ValueError(
                    "Header expects a second-stage image; provide --second"
                )

            kernel = args.kernel.read_bytes()
            ramdisk = args.ramdisk.read_bytes()
            second = args.second.read_bytes() if args.second else b""

        dt = args.dt.read_bytes()

        if args.avb_reserve < 0:
            raise ValueError("AVB reserve cannot be negative")

        max_size = args.partition_size - args.avb_reserve

        if max_size <= 0:
            raise ValueError("Invalid partition size or AVB reserve")

        image = build_image(
            template,
            kernel,
            ramdisk,
            second,
            dt,
        )

        if len(image) > max_size:
            raise ValueError(
                f"Image too large: {len(image):,} bytes. "
                f"Maximum before AVB: {max_size:,} bytes."
            )

        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_bytes(image)

        print(f"Created: {args.output}")
        print(f"Image size: {len(image):,} bytes")
        print(f"Partition capacity: {args.partition_size:,} bytes")
        print(f"AVB reserve: {args.avb_reserve:,} bytes")
        print(f"Available before AVB: {max_size - len(image):,} bytes")
        print(f"Page size: {template['page_size']}")
        print(f"Kernel size: {len(kernel):,} bytes")
        print(f"Ramdisk size: {len(ramdisk):,} bytes")
        print(f"Second size: {len(second):,} bytes")
        print(f"SPRD DT size: {len(dt):,} bytes")
        print(f"Kernel address: 0x{template['kernel_addr']:08x}")
        print(f"Ramdisk address: 0x{template['ramdisk_addr']:08x}")
        print(f"Legacy SHA-1: {image[HEADER_ID:HEADER_ID + 20].hex()}")

        return 0

    except (OSError, ValueError, struct.error) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
