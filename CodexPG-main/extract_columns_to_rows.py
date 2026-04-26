#!/usr/bin/env python3
"""Extract the first two Excel columns, transpose them into rows, and save them."""

from __future__ import annotations

import argparse
from pathlib import Path

from openpyxl import Workbook, load_workbook


def extract_and_transpose(input_file: Path, output_file: Path, sheet_name: str | None = None) -> None:
    workbook = load_workbook(input_file, data_only=True)

    if sheet_name:
        if sheet_name not in workbook.sheetnames:
            available = ", ".join(workbook.sheetnames)
            raise ValueError(f"Sheet '{sheet_name}' not found. Available sheets: {available}")
        source_sheet = workbook[sheet_name]
    else:
        source_sheet = workbook[workbook.sheetnames[0]]

    col1_values = []
    col2_values = []

    for row in source_sheet.iter_rows(min_col=1, max_col=2, values_only=True):
        col1_values.append(row[0])
        col2_values.append(row[1] if len(row) > 1 else None)

    output_workbook = Workbook()
    output_sheet = output_workbook.active
    output_sheet.title = "Extracted Data"

    for column_index, values in enumerate((col1_values, col2_values), start=1):
        for row_index, value in enumerate(values, start=1):
            output_sheet.cell(row=column_index, column=row_index, value=value)

    output_workbook.save(output_file)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Read the first two columns from an Excel file and write them as rows to a new Excel file."
    )
    parser.add_argument("input_file", type=Path, help="Path to the input .xlsx file")
    parser.add_argument("output_file", type=Path, help="Path to the output .xlsx file")
    parser.add_argument(
        "--sheet",
        dest="sheet_name",
        help="Optional sheet name. If omitted, the first sheet is used.",
    )
    args = parser.parse_args()

    extract_and_transpose(args.input_file, args.output_file, args.sheet_name)
    print(f"Created output file: {args.output_file}")


if __name__ == "__main__":
    main()
