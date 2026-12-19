"""Expose the batch CLI and write a complete report atomically on the destination filesystem."""

import argparse
import asyncio
import json
import logging
import os
import sys
from pathlib import Path
from tempfile import NamedTemporaryFile

from pydantic import ValidationError

from .config import Settings
from .models import Result
from .pipeline import run_batch


def write_output(path: Path, results: list[Result]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary: Path | None = None
    try:
        with NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=path.parent,
            prefix=f".{path.name}.",
            delete=False,
        ) as handle:
            temporary = Path(handle.name)
            json.dump(
                [result.model_dump(mode="json") for result in results],
                handle,
                indent=2,
                ensure_ascii=False,
                allow_nan=False,
            )
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(temporary, 0o644)
        temporary.replace(path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Enrich public company domains into evidence-backed JSON."
    )
    parser.add_argument("domains", nargs="+", help="company domains or HTTPS origins")
    parser.add_argument("-o", "--output", type=Path, default=Path("outputs/output.json"))
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    try:
        settings = Settings()
        results = asyncio.run(run_batch(args.domains, settings))
        write_output(args.output, results)
    except (ValidationError, ValueError) as error:
        errors = (
            error.errors(include_input=False, include_url=False)
            if isinstance(error, ValidationError)
            else []
        )
        fields = ", ".join(".".join(map(str, item["loc"])) or "pricing settings" for item in errors)
        print(
            f"Invalid configuration: {fields or 'check context encoding and endpoint'}",
            file=sys.stderr,
        )
        return 2
    except OSError:
        print("Unable to write the output file or initialize the tokenizer.", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        return 130
    print(f"Wrote {len(results)} result(s) to {args.output}")
    return int(all(result.status == "failed" for result in results))


if __name__ == "__main__":
    raise SystemExit(main())
