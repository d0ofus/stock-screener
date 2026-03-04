"use client";

import { ColumnDef, flexRender, getCoreRowModel, useReactTable } from "@tanstack/react-table";
import { useMemo } from "react";

interface ResultsTableProps {
  rows: Record<string, unknown>[];
  selectedTicker: string | null;
  onSelectRow: (row: Record<string, unknown>) => void;
}

export function ResultsTable({ rows, selectedTicker, onSelectRow }: ResultsTableProps) {
  const columns = useMemo<ColumnDef<Record<string, unknown>>[]>(() => {
    if (!rows.length) return [];
    const keys = Object.keys(rows[0]);
    return keys.map((key) => ({
      id: key,
      header: key,
      accessorFn: (row) => row[key]
    }));
  }, [rows]);

  const table = useReactTable({
    data: rows,
    columns,
    getCoreRowModel: getCoreRowModel()
  });

  if (!rows.length) return <div className="muted">No rows yet.</div>;

  return (
    <div className="table-shell">
      <table>
        <thead>
          {table.getHeaderGroups().map((headerGroup) => (
            <tr key={headerGroup.id}>
              {headerGroup.headers.map((header) => (
                <th key={header.id}>
                  {header.isPlaceholder ? null : flexRender(header.column.columnDef.header, header.getContext())}
                </th>
              ))}
            </tr>
          ))}
        </thead>
        <tbody>
          {table.getRowModel().rows.map((row) => {
            const ticker = String(row.original.ticker ?? "");
            return (
              <tr
                key={row.id}
                onClick={() => onSelectRow(row.original)}
                className={ticker === selectedTicker ? "selected" : ""}
              >
                {row.getVisibleCells().map((cell) => (
                  <td key={cell.id}>{String(flexRender(cell.column.columnDef.cell, cell.getContext()) ?? "")}</td>
                ))}
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

