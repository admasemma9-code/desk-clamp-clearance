"""Batch-check one desk-clamp depth measurement. By Rebabee."""

import argparse
import csv
from decimal import Decimal, localcontext
import io
from pathlib import Path
import re
import sys


INPUT_FIELDS = (
    "measurement_id", "available_depth", "available_unit", "pad_depth", "pad_unit"
)
OUTPUT_FIELDS = (
    "measurement_id", "record", "status", "unit", "clearance", "error"
)
NUMBER = re.compile(r"[0-9]+(?:\.[0-9]+)?\Z", re.ASCII)
IDENTIFIER = re.compile(r"[A-Za-z0-9][A-Za-z0-9_. -]{0,79}\Z", re.ASCII)


class FormatError(ValueError):
    """The file cannot be interpreted as the expected table."""


def depth(value, field, allow_zero):
    value = value.strip()
    if not value:
        raise ValueError(field + " is missing")
    if len(value) > 100 or not NUMBER.fullmatch(value):
        raise ValueError(field + " must be an unsigned plain decimal (max 100 characters)")
    result = Decimal(value)
    if not allow_zero and result == 0:
        raise ValueError(field + " must be greater than zero")
    return result


def check(row):
    """Return (status, unit, margin); reject incomplete or invalid measurements."""
    identifier = row["measurement_id"].strip()
    if not IDENTIFIER.fullmatch(identifier):
        raise ValueError("measurement_id must start with a letter or digit; use up to 80 letters, digits, spaces, periods, hyphens or underscores")
    available_unit = row["available_unit"].strip()
    pad_unit = row["pad_unit"].strip()
    if available_unit not in ("in", "mm") or pad_unit not in ("in", "mm"):
        raise ValueError("both units must be in or mm (lowercase)")
    if available_unit != pad_unit:
        raise ValueError("mixed units: measure both depths in the same unit")
    available = depth(row["available_depth"], "available_depth", allow_zero=True)
    pad = depth(row["pad_depth"], "pad_depth", allow_zero=False)
    # Enough precision for every accepted input, independent of the global context.
    with localcontext() as context:
        context.prec = 202
        margin = available - pad
    status = "shortfall" if margin < 0 else "boundary" if margin == 0 else "positive_margin"
    text = format(margin, "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return status, available_unit, text


def report(source):
    """Read a CSV stream and return (CSV text, has_invalid_rows)."""
    reader = csv.DictReader(source, strict=True)
    fields = reader.fieldnames
    if fields is None or len(fields) != len(INPUT_FIELDS) or set(fields) != set(INPUT_FIELDS):
        raise FormatError("expected exactly these headers: " + ",".join(INPUT_FIELDS))
    result = io.StringIO(newline="")
    writer = csv.DictWriter(result, fieldnames=OUTPUT_FIELDS, lineterminator="\n")
    writer.writeheader()
    count = 0
    invalid = False
    for count, row in enumerate(reader, start=1):
        if None in row or any(value is None for value in row.values()):
            raise FormatError("record %d has the wrong number of columns" % count)
        identifier = row["measurement_id"].strip()
        # Invalid identifiers are deliberately not echoed into spreadsheet cells.
        safe_id = identifier if IDENTIFIER.fullmatch(identifier) else ""
        record = dict(measurement_id=safe_id, record=count, status="invalid",
                      unit="", clearance="", error="")
        try:
            status, unit, margin = check(row)
            record.update(status=status, unit=unit, clearance=margin)
        except ValueError as error:
            invalid = True
            record["error"] = str(error)
        writer.writerow(record)
    if not count:
        raise FormatError("no measurement records; fill in at least one row")
    return result.getvalue(), invalid


def main(argv=None):
    parser = argparse.ArgumentParser(description="Subtract clamp pad depth from available underside depth; checks one dimension only.")
    parser.add_argument("input", type=Path, help="UTF-8 CSV measurement file")
    parser.add_argument("-o", "--output", type=Path, help="new output CSV; defaults to standard output; never overwrites a file")
    args = parser.parse_args(argv)
    try:
        if args.output and args.output.resolve() == args.input.resolve():
            raise FormatError("input and output must be different files")
        with args.input.open("r", encoding="utf-8-sig", newline="") as source:
            text, invalid = report(source)
        if args.output:
            with args.output.open("x", encoding="utf-8", newline="") as target:
                target.write(text)
        else:
            sys.stdout.write(text)
        return 1 if invalid else 0
    except (OSError, UnicodeError, csv.Error, FormatError) as error:
        print("Error: " + str(error), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
