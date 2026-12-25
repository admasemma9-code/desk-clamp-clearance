# Desk clamp clearance

Compare several desks and monitor arm clamps from one CSV file. This offline tool from Rebabee needs Python 3 and uses only the standard library. It makes no network requests.

Measure the clear underside depth from the desk's rear edge to the first rail, lip, cable tray or other obstruction along the intended clamp-pad contact area. Measure the full lower pad's contact depth in that same direction. Do not substitute the clamp's opening height for pad depth. On an uneven desk, check the entire contact area. This script compares one depth at a time.

```text
clearance = available underside depth - lower pad contact depth
```

| Result | Meaning |
| --- | --- |
| Negative (`shortfall`) | The pad extends beyond the measured clear depth. |
| Zero (`boundary`) | The two depths are equal, with no measured allowance. |
| Positive (`positive_margin`) | This single depth comparison leaves the reported margin. |

**None of these results establishes safe mounting or full compatibility.** Measurement uncertainty, pad shape, clamp thickness range, desktop material, contact area, frame geometry, load and the manufacturer's installation requirements still matter. Allow for measurement error at the boundary. For a wider desk layout check, use the [Rebabee Monitor Arm & Desk Clamp Checker](https://rebabee.com/monitor-arm-desk-clamp-checker/) alongside the manufacturer's instructions.

## Try the examples

From this folder, run the commands in PowerShell or another terminal with Python 3 available. On Windows, `py -3` can replace `python`.

```text
python -B clearance.py examples.csv
python -B clearance.py examples.csv -o results.csv
python -B -m unittest -v
```

The example results are `-1 in`, `0 mm`, `15 mm` and `0.1 in`. Compare the output with `expected.csv`. `-o` creates a new file and refuses to overwrite an existing one. Choose a fresh filename for each run. Without `-o`, the report goes to standard output.

## Fill in a measurement sheet

Copy `blank.csv`, retain its header and add one row per measurement. The table below shows two examples.

```csv
measurement_id,available_depth,available_unit,pad_depth,pad_unit
desk-A,90,mm,75,mm
desk-B,2,in,3,in
```

- Use 1–80 characters for `measurement_id`. Start with a letter or digit, then use letters, digits, spaces, periods, hyphens or underscores. Keep identifiers unique if you want to distinguish repeated measurements. The script also reports the record number.
- Use zero or a positive number for `available_depth`. Zero means no measured clear depth.
- Use a positive number for `pad_depth`.
- Both units must be lowercase `in` or `mm`, and must match **within the row**. Different rows may use different units. There is no automatic unit conversion.
- Numbers use a decimal point, without signs, thousands separators, unit suffixes or scientific notation. Surrounding spaces are ignored. Each number may contain up to 100 characters. Decimal arithmetic avoids binary rounding artifacts, but cannot improve measurement accuracy.

The column order may change, but the five exact column names must each appear once. UTF-8 files with or without a byte-order mark are accepted. Entirely empty lines are skipped by the CSV reader. A header-only template is rejected until it has a measurement row.

## Read the report

The output contains the identifier, 1-based data record number, status, unit, signed clearance and an error column. Invalid measurements get `status=invalid` and a reason, with no clearance. Other rows still receive results. An invalid identifier is not echoed into the output. For example, mixed units or a missing depth cannot silently become a zero margin.

## Exit codes

| Code | Meaning |
| --- | --- |
| `0` | All measurement rows were valid. Negative or zero margins still return `0`. Inspect the status column. |
| `1` | The report was produced, but at least one measurement was invalid. |
| `2` | File/encoding error, malformed CSV, wrong headers/column count, empty table, or an output-file conflict. No measurement report is written for input format failures. |

With `-o`, the complete input is checked before the output file is created. The program keeps the small batch report in memory. It is intended for measurement sheets, not large data pipelines. It does not evaluate desk strength, monitor weight, torque, installation safety or product suitability.

## Interactive lesson

Open the [interactive lesson](https://admasemma9-code.github.io/desk-clamp-clearance/) for a side-section diagram of the depth overlap and a matching CSV input row to copy. The page works offline after saving it locally. Calculations run in your browser without network requests.

For the armrest-to-rail and clamp-pad formulas together, see the [Arm-Rail & Desk-Clamp Clearance Quick Reference](https://admasemma9-code.github.io/desk-clamp-clearance/reference.html).

## License

[MIT](LICENSE).
