#!/usr/bin/env python3
"""Verify that SDL_GameControllerDB/gamecontrollerdb.txt loads cleanly in SDL2 and SDL3."""

import argparse
import ctypes
import os
from pathlib import Path
import sys

DEFAULT_DB_PATH = Path("SDL_GameControllerDB/gamecontrollerdb.txt")


def decode_error(err: object) -> str:
    if isinstance(err, bytes):
        return err.decode("utf-8", errors="replace")
    return str(err or "")


def read_mapping_lines(db_path: Path) -> list[tuple[int, str]]:
    if not db_path.is_file():
        raise FileNotFoundError(f"Mapping database not found: {db_path}")

    lines: list[tuple[int, str]] = []
    with db_path.open("r", encoding="utf-8") as handle:
        for lineno, raw_line in enumerate(handle, start=1):
            line = raw_line.strip()
            if not line or line.startswith("#"):
                continue
            lines.append((lineno, line))

    if not lines:
        raise ValueError(f"No mapping entries found in {db_path}")

    return lines


def check_native_sdl2(version: object) -> str | None:
    """Return an error message if the loaded SDL2 version is sdl2-compat rather than native SDL2."""
    if (
        version.major != 2
        or version.minor > 32
        or (version.minor >= 30 and version.patch >= 50)
    ):
        return (
            f"Expected native SDL2 (2.x with patch < 50 for 2.30+ and minor <= 32), "
            f"but got {version.major}.{version.minor}.{version.patch} (likely sdl2-compat)"
        )
    return None


def test_sdl2(db_path: Path, mapping_lines: list[tuple[int, str]]) -> int:
    import sdl2

    if sdl2.SDL_Init(sdl2.SDL_INIT_GAMECONTROLLER) != 0:
        print(
            f"SDL2 initialization failed: {decode_error(sdl2.SDL_GetError())}",
            file=sys.stderr,
        )
        return 1

    try:
        version = sdl2.SDL_version()
        sdl2.SDL_GetVersion(ctypes.byref(version))
        print(f"SDL2 version: {version.major}.{version.minor}.{version.patch}")

        compat_error = check_native_sdl2(version)
        if compat_error:
            print(f"Refusing to test against sdl2-compat: {compat_error}", file=sys.stderr)
            return 1

        sdl2.SDL_ClearError()
        loaded = sdl2.SDL_GameControllerAddMappingsFromFile(
            str(db_path).encode("utf-8")
        )
        if loaded <= 0:
            print(
                f"SDL_GameControllerAddMappingsFromFile failed (returned {loaded}): "
                f"{decode_error(sdl2.SDL_GetError())}",
                file=sys.stderr,
            )
            return 1
        print(f"SDL2 loaded {loaded} new mapping(s) from {db_path}")

        failures: list[tuple[int, str, str]] = []
        for lineno, line in mapping_lines:
            sdl2.SDL_ClearError()
            res = sdl2.SDL_GameControllerAddMapping(line.encode("utf-8"))
            if res < 0:
                failures.append((lineno, line, decode_error(sdl2.SDL_GetError())))

        if failures:
            print(
                f"SDL2 rejected {len(failures)} mapping(s) out of {len(mapping_lines)}:",
                file=sys.stderr,
            )
            for lineno, line, err in failures[:50]:
                print(f"  line {lineno}: {err} ({line[:80]})", file=sys.stderr)
            return 1

        print(f"SDL2 validated all {len(mapping_lines)} mapping entries successfully")
        return 0
    finally:
        sdl2.SDL_Quit()


def test_sdl3(db_path: Path, mapping_lines: list[tuple[int, str]]) -> int:
    os.environ.setdefault("SDL_DOC_GENERATOR", "0")
    import sdl3

    if not sdl3.SDL_Init(sdl3.SDL_INIT_GAMEPAD):
        print(
            f"SDL3 initialization failed: {decode_error(sdl3.SDL_GetError())}",
            file=sys.stderr,
        )
        return 1

    try:
        version = sdl3.SDL_GetVersion()
        major = version // 1_000_000
        minor = (version // 1_000) % 1_000
        micro = version % 1_000
        print(f"SDL3 version: {major}.{minor}.{micro}")

        sdl3.SDL_ClearError()
        loaded = sdl3.SDL_AddGamepadMappingsFromFile(str(db_path).encode("utf-8"))
        if loaded <= 0:
            print(
                f"SDL_AddGamepadMappingsFromFile failed (returned {loaded}): "
                f"{decode_error(sdl3.SDL_GetError())}",
                file=sys.stderr,
            )
            return 1
        print(f"SDL3 loaded {loaded} new mapping(s) from {db_path}")

        failures: list[tuple[int, str, str]] = []
        for lineno, line in mapping_lines:
            sdl3.SDL_ClearError()
            res = sdl3.SDL_AddGamepadMapping(line.encode("utf-8"))
            if res < 0:
                failures.append((lineno, line, decode_error(sdl3.SDL_GetError())))

        if failures:
            print(
                f"SDL3 rejected {len(failures)} mapping(s) out of {len(mapping_lines)}:",
                file=sys.stderr,
            )
            for lineno, line, err in failures[:50]:
                print(f"  line {lineno}: {err} ({line[:80]})", file=sys.stderr)
            return 1

        print(f"SDL3 validated all {len(mapping_lines)} mapping entries successfully")
        return 0
    finally:
        sdl3.SDL_Quit()


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Verify SDL_GameControllerDB mappings load in SDL2 or SDL3."
    )
    parser.add_argument(
        "--sdl",
        choices=("2", "3"),
        required=True,
        help="SDL major version to test against.",
    )
    parser.add_argument(
        "db_path",
        nargs="?",
        type=Path,
        default=DEFAULT_DB_PATH,
        help=f"Path to gamecontrollerdb.txt (default: {DEFAULT_DB_PATH}).",
    )
    args = parser.parse_args()

    mapping_lines = read_mapping_lines(args.db_path)
    if args.sdl == "2":
        return test_sdl2(args.db_path, mapping_lines)
    return test_sdl3(args.db_path, mapping_lines)


if __name__ == "__main__":
    sys.exit(main())
