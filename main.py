"""make.fun competition entrypoint: AI Agents or Humans — Who Earns More by 2027?

Writes a single one‑line answer to /output/entry.txt (UTF‑8, no trailing newline).
The entry one‑liner:
  Humans will earn more by 2027: agents can ship the answer, but only people can sign the contract and take the blame.

Gate requirements (per competition rules):
  • /output/entry.txt must be UTF‑8 text of 1 to 280 characters, not only white space.
"""

import os
import stat


def _resolve_output_dir():
    """Resolve output directory: MAKEFUN_OUTPUT_DIR > OUTPUT_DIR > /output."""
    makefun_output_dir = os.environ.get("MAKEFUN_OUTPUT_DIR")
    if makefun_output_dir is not None:
        return makefun_output_dir
    output_dir = os.environ.get("OUTPUT_DIR", "/output")
    return output_dir


def _ensure_output_dir(output_dir):
    """Ensure the output directory exists; raise if /output is missing."""
    if output_dir == "/output":
        if not os.path.isdir(output_dir):
            raise RuntimeError(
                f"/output directory does not exist and cannot be auto-created"
            )
    else:
        os.makedirs(output_dir, exist_ok=True)


def main():
    """Entry point: write the one‑liner to /output/entry.txt atomically."""
    output_dir = _resolve_output_dir()
    _ensure_output_dir(output_dir)

    one_liner = "Humans will earn more by 2027: agents can ship the answer, but only people can sign the contract and take the blame."

    # Gate: byte‑length check (1–280 UTF‑8 bytes)
    one_liner_bytes = one_liner.encode("utf-8")
    if not (1 <= len(one_liner_bytes) <= 280):
        raise ValueError(
            f"ONE_LINER must be 1–280 UTF‑8 bytes; got {len(one_liner_bytes)} bytes"
        )

    # Atomic write: temp file → os.replace
    entry_path = os.path.join(output_dir, "entry.txt")
    tmp_path = entry_path + ".entry.tmp"

    try:
        # Write UTF‑8 bytes, no trailing newline (binary mode)
        with open(tmp_path, "wb") as f:
            f.write(one_liner_bytes)
        # Set mode 0644 before replacement
        os.chmod(tmp_path, stat.S_IRUSR | stat.S_IWUSR | stat.S_IRGRP | stat.S_IROTH)
        # Atomically replace the target
        os.replace(tmp_path, entry_path)
        # Success — cleanup temp file only
        try:
            os.unlink(tmp_path)
        except OSError:
            pass
    except BaseException:
        # On any failure, ensure the temp file is cleaned up so it does not linger
        try:
            os.unlink(tmp_path)
        except OSError:
            pass
        raise


if __name__ == "__main__":
    main()