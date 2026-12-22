"""Offline behavior checks for the standalone Rebabee measurement tool."""

import contextlib
import csv
from decimal import localcontext
import io
from pathlib import Path
import tempfile
import unittest

import clearance


HERE = Path(__file__).resolve().parent
HEADER = ",".join(clearance.INPUT_FIELDS) + "\n"


def measurement(available="90", pad="75", available_unit="mm", pad_unit="mm"):
    return dict(measurement_id="desk-A", available_depth=available,
                available_unit=available_unit, pad_depth=pad, pad_unit=pad_unit)


class MeasurementTests(unittest.TestCase):
    def test_three_margin_cases(self):
        for available, pad, unit, expected in (
            ("2", "3", "in", ("shortfall", "in", "-1")),
            ("75", "75", "mm", ("boundary", "mm", "0")),
            ("90", "75", "mm", ("positive_margin", "mm", "15")),
        ):
            with self.subTest(expected=expected):
                self.assertEqual(clearance.check(measurement(available, pad, unit, unit)), expected)

    def test_exact_decimal(self):
        self.assertEqual(clearance.check(measurement("3.1", "3"))[2], "0.1")

    def test_precision_independent_of_global_context(self):
        with localcontext() as context:
            context.prec = 3
            self.assertEqual(clearance.check(measurement("123456789.0000001", "123456789"))[2], "0.0000001")

    def test_tiny_shortfall_is_not_rounded_to_zero(self):
        self.assertEqual(clearance.check(measurement("1", "1.000000001")), ("shortfall", "mm", "-0.000000001"))

    def test_zero_available_depth(self):
        self.assertEqual(clearance.check(measurement("0", "3"))[2], "-3")

    def test_zero_pad_is_invalid(self):
        with self.assertRaisesRegex(ValueError, "greater than zero"):
            clearance.check(measurement(pad="0.00"))

    def test_invalid_values_on_either_side(self):
        for value in ("", " ", "-1", "+2", "NaN", "Infinity", "inf", "1e3", "1,000", "2 in", ".5", "1.", "True", "９０", "9" * 101):
            for field in ("available_depth", "pad_depth"):
                with self.subTest(value=value, field=field):
                    row = measurement()
                    row[field] = value
                    with self.assertRaises(ValueError):
                        clearance.check(row)

    def test_invalid_or_mixed_units(self):
        for units in (("in", "mm"), ("", "mm"), ("mm", ""), ("cm", "cm"), ("IN", "IN")):
            with self.subTest(units=units), self.assertRaises(ValueError):
                clearance.check(measurement(available_unit=units[0], pad_unit=units[1]))

    def test_whitespace_is_trimmed(self):
        self.assertEqual(clearance.check(measurement(" 090.00 ", " 075.000 ", " mm ", "mm"))[2], "15")

    def test_identifiers(self):
        for identifier in ("", "=SUM(A1)", "+desk", "@desk", "a" * 81, "desk\nA"):
            row = measurement()
            row["measurement_id"] = identifier
            with self.subTest(identifier=identifier), self.assertRaises(ValueError):
                clearance.check(row)


class ReportTests(unittest.TestCase):
    def test_examples_match_expected(self):
        with (HERE / "examples.csv").open(newline="", encoding="utf-8") as source:
            output, invalid = clearance.report(source)
        self.assertFalse(invalid)
        self.assertEqual(output, (HERE / "expected.csv").read_text(encoding="utf-8"))

    def test_invalid_row_does_not_hide_later_rows(self):
        text = HEADER + "bad,2,in,3,mm\ngood,90,mm,75,mm\nmissing,,mm,75,mm\n"
        output, invalid = clearance.report(io.StringIO(text))
        rows = list(csv.DictReader(io.StringIO(output)))
        self.assertTrue(invalid)
        self.assertEqual([row["status"] for row in rows], ["invalid", "positive_margin", "invalid"])
        self.assertEqual(rows[1]["clearance"], "15")
        self.assertEqual(rows[2]["record"], "3")
        self.assertIn("missing", rows[2]["error"])

    def test_invalid_identifier_not_echoed(self):
        output, invalid = clearance.report(io.StringIO(HEADER + "=SUM(A1),90,mm,75,mm\n"))
        self.assertTrue(invalid)
        self.assertEqual(list(csv.DictReader(io.StringIO(output)))[0]["measurement_id"], "")

    def test_bad_headers(self):
        for header in ("", "a,b\n", HEADER.replace("pad_unit", "available_unit"), HEADER.rstrip() + ",extra\n"):
            with self.subTest(header=header), self.assertRaises(clearance.FormatError):
                clearance.report(io.StringIO(header))

    def test_reordered_headers(self):
        text = "pad_unit,pad_depth,available_unit,available_depth,measurement_id\nmm,75,mm,90,desk\n"
        output, invalid = clearance.report(io.StringIO(text))
        self.assertFalse(invalid)
        self.assertEqual(list(csv.DictReader(io.StringIO(output)))[0]["clearance"], "15")

    def test_wrong_column_count(self):
        for row in ("desk,90,mm,75\n", "desk,90,mm,75,mm,extra\n"):
            with self.subTest(row=row), self.assertRaises(clearance.FormatError):
                clearance.report(io.StringIO(HEADER + row))

    def test_unclosed_csv_quote(self):
        with self.assertRaises(csv.Error):
            clearance.report(io.StringIO(HEADER + '"desk,90,mm,75,mm\n'))

    def test_blank_template_rejected(self):
        with self.assertRaisesRegex(clearance.FormatError, "no measurement"):
            clearance.report(io.StringIO(HEADER + "\n"))


class CommandTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="test-", dir=HERE)
        self.addCleanup(self.temp.cleanup)
        self.folder = Path(self.temp.name)

    def run_command(self, text, output=False, encoding="utf-8"):
        source = self.folder / "input.csv"
        source.write_text(text, encoding=encoding)
        args = [str(source)]
        target = self.folder / "output.csv"
        if output:
            args += ["-o", str(target)]
        stdout, stderr = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            code = clearance.main(args)
        return code, stdout.getvalue(), stderr.getvalue(), target

    def test_stdout_and_bom(self):
        code, stdout, stderr, _ = self.run_command(HEADER + "desk,90,mm,75,mm\n", encoding="utf-8-sig")
        self.assertEqual(code, 0)
        self.assertIn("positive_margin,mm,15", stdout)
        self.assertEqual(stderr, "")

    def test_invalid_measurement_exit_one_with_report(self):
        code, _, _, target = self.run_command(HEADER + "desk,,mm,75,mm\n", output=True)
        self.assertEqual(code, 1)
        self.assertIn("invalid", target.read_text(encoding="utf-8"))

    def test_format_error_writes_no_report(self):
        code, stdout, stderr, target = self.run_command(HEADER + "desk,90,mm,75,mm\nbroken,1\n", output=True)
        self.assertEqual(code, 2)
        self.assertEqual(stdout, "")
        self.assertIn("wrong number", stderr)
        self.assertFalse(target.exists())

    def test_existing_output_preserved(self):
        target = self.folder / "output.csv"
        target.write_text("keep", encoding="utf-8")
        code, _, _, _ = self.run_command(HEADER + "desk,90,mm,75,mm\n", output=True)
        self.assertEqual(code, 2)
        self.assertEqual(target.read_text(encoding="utf-8"), "keep")

    def test_input_cannot_be_output(self):
        path = self.folder / "input.csv"
        text = HEADER + "desk,90,mm,75,mm\n"
        path.write_text(text, encoding="utf-8")
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(clearance.main([str(path), "-o", str(path)]), 2)
        self.assertEqual(path.read_text(encoding="utf-8"), text)

    def test_missing_file(self):
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(clearance.main([str(self.folder / "absent.csv")]), 2)

    def test_bad_encoding(self):
        path = self.folder / "bad.csv"
        path.write_bytes(b"\xff\xfe\x00")
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(clearance.main([str(path)]), 2)


if __name__ == "__main__":
    unittest.main()
