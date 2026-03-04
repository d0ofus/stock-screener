"use client";

import { useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api } from "@/lib/api";
import { FilterCondition, FilterGroup, OperatorType, PostFilter } from "@/lib/types";

const EMPTY_CONDITION: FilterCondition = { field: "close", op: "gt", value: 10 };

function ConditionEditor({
  fields,
  operators,
  condition,
  onChange,
  onRemove
}: {
  fields: string[];
  operators: Record<string, OperatorType[]>;
  condition: FilterCondition;
  onChange: (next: FilterCondition) => void;
  onRemove: () => void;
}) {
  const fieldOperators = operators[condition.field] ?? ["eq"];
  const op = fieldOperators.includes(condition.op) ? condition.op : fieldOperators[0];
  const valueString = Array.isArray(condition.value) ? condition.value.join(",") : String(condition.value);

  return (
    <div className="row">
      <input
        list="tv-fields"
        value={condition.field}
        onChange={(event) => {
          const nextField = event.target.value;
          const nextOps = operators[nextField] ?? ["eq"];
          onChange({ ...condition, field: nextField, op: nextOps[0] });
        }}
      />
      <select value={op} onChange={(event) => onChange({ ...condition, op: event.target.value as OperatorType })}>
        {fieldOperators.map((candidate) => (
          <option key={candidate} value={candidate}>
            {candidate}
          </option>
        ))}
      </select>
      <input
        value={valueString}
        onChange={(event) => onChange({ ...condition, value: parseConditionValue(event.target.value) })}
      />
      {op === "between" ? (
        <input
          value={condition.value_to ? String(condition.value_to) : ""}
          onChange={(event) => onChange({ ...condition, value_to: Number(event.target.value) })}
        />
      ) : null}
      <button className="btn danger" onClick={onRemove}>
        Remove
      </button>
      <datalist id="tv-fields">
        {fields.map((field) => (
          <option key={field} value={field} />
        ))}
      </datalist>
    </div>
  );
}

function parseConditionValue(raw: string): string | number | string[] | number[] {
  if (raw.includes(",")) {
    const split = raw.split(",").map((item) => item.trim());
    return split.map((item) => {
      const value = Number(item);
      return Number.isFinite(value) ? value : item;
    }) as Array<string | number>;
  }
  const numeric = Number(raw);
  if (Number.isFinite(numeric)) return numeric;
  return raw;
}

function defaultGroup(): FilterGroup {
  return { logic: "ALL", conditions: [EMPTY_CONDITION], groups: [] };
}

export default function PresetsPage() {
  const queryClient = useQueryClient();
  const [name, setName] = useState("Custom Scan");
  const [description, setDescription] = useState("");
  const [includeEtfs, setIncludeEtfs] = useState(false);
  const [columnSearch, setColumnSearch] = useState("");
  const [selectedColumns, setSelectedColumns] = useState<string[]>(["ticker", "name", "exchange", "close", "volume"]);
  const [topGroup, setTopGroup] = useState<FilterGroup>(defaultGroup());
  const [childGroups, setChildGroups] = useState<FilterGroup[]>([]);
  const [sortField, setSortField] = useState("close");
  const [sortDirection, setSortDirection] = useState<"asc" | "desc">("desc");
  const [postFilter, setPostFilter] = useState<PostFilter>({
    key: "close_within_pct_52w_high",
    value: 2
  });

  const fieldsQuery = useQuery({ queryKey: ["meta-fields"], queryFn: api.fields });
  const presetsQuery = useQuery({ queryKey: ["presets"], queryFn: api.listPresets });

  const createMutation = useMutation({
    mutationFn: (payload: Record<string, unknown>) => api.createPreset(payload),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["presets"] })
  });
  const deleteMutation = useMutation({
    mutationFn: (id: number) => api.deletePreset(id),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["presets"] })
  });

  const fields = fieldsQuery.data?.fields ?? [];
  const operators = fieldsQuery.data?.operators ?? {};

  const filteredFields = useMemo(() => {
    const query = columnSearch.trim().toLowerCase();
    if (!query) return fields.slice(0, 100);
    return fields.filter((field) => field.toLowerCase().includes(query)).slice(0, 100);
  }, [fields, columnSearch]);

  function addConditionToTopGroup() {
    setTopGroup((prev) => ({ ...prev, conditions: [...prev.conditions, { ...EMPTY_CONDITION }] }));
  }

  function addChildGroup() {
    setChildGroups((prev) => [...prev, defaultGroup()]);
  }

  function buildPayload() {
    return {
      name,
      description,
      universe: { market: "america", include_etfs: includeEtfs },
      columns: selectedColumns,
      filters: { ...topGroup, groups: childGroups },
      sorts: [{ field: sortField, direction: sortDirection }],
      post_filters: [postFilter]
    };
  }

  return (
    <section className="grid-2">
      <div className="card stack">
        <h2>Preset Builder</h2>
        <label>
          Preset Name
          <input value={name} onChange={(event) => setName(event.target.value)} />
        </label>
        <label>
          Description
          <textarea value={description} onChange={(event) => setDescription(event.target.value)} />
        </label>
        <div className="row">
          <label>
            Universe
            <select value={includeEtfs ? "stocks_etf" : "stocks"} onChange={(event) => setIncludeEtfs(event.target.value === "stocks_etf")}>
              <option value="stocks">US Stocks</option>
              <option value="stocks_etf">US Stocks + ETFs</option>
            </select>
          </label>
          <label>
            Top Logic
            <select
              value={topGroup.logic}
              onChange={(event) => setTopGroup((prev) => ({ ...prev, logic: event.target.value as "ALL" | "ANY" }))}
            >
              <option value="ALL">ALL (AND)</option>
              <option value="ANY">ANY (OR)</option>
            </select>
          </label>
        </div>

        <h3>Columns</h3>
        <label>
          Search fields
          <input value={columnSearch} onChange={(event) => setColumnSearch(event.target.value)} />
        </label>
        <div className="row" style={{ flexWrap: "wrap" }}>
          {filteredFields.map((field) => {
            const active = selectedColumns.includes(field);
            return (
              <button
                key={field}
                className={`btn ${active ? "secondary" : "ghost"}`}
                onClick={() =>
                  setSelectedColumns((prev) =>
                    active ? prev.filter((item) => item !== field) : [...prev, field]
                  )
                }
              >
                {field}
              </button>
            );
          })}
        </div>

        <h3>Filters</h3>
        <div className="stack">
          {topGroup.conditions.map((condition, index) => (
            <ConditionEditor
              key={`top-${index}`}
              fields={fields}
              operators={operators}
              condition={condition}
              onChange={(next) =>
                setTopGroup((prev) => ({
                  ...prev,
                  conditions: prev.conditions.map((item, itemIndex) => (itemIndex === index ? next : item))
                }))
              }
              onRemove={() =>
                setTopGroup((prev) => ({
                  ...prev,
                  conditions: prev.conditions.filter((_, itemIndex) => itemIndex !== index)
                }))
              }
            />
          ))}
          <button className="btn ghost" onClick={addConditionToTopGroup}>
            Add Condition
          </button>
        </div>

        <h3>Groups (ALL/ANY)</h3>
        <div className="stack">
          {childGroups.map((group, groupIndex) => (
            <div className="card stack" key={`group-${groupIndex}`}>
              <div className="row" style={{ justifyContent: "space-between" }}>
                <strong>Group {groupIndex + 1}</strong>
                <select
                  value={group.logic}
                  onChange={(event) =>
                    setChildGroups((prev) =>
                      prev.map((item, index) =>
                        index === groupIndex ? { ...item, logic: event.target.value as "ALL" | "ANY" } : item
                      )
                    )
                  }
                >
                  <option value="ALL">ALL</option>
                  <option value="ANY">ANY</option>
                </select>
              </div>
              {group.conditions.map((condition, conditionIndex) => (
                <ConditionEditor
                  key={`group-${groupIndex}-condition-${conditionIndex}`}
                  fields={fields}
                  operators={operators}
                  condition={condition}
                  onChange={(next) =>
                    setChildGroups((prev) =>
                      prev.map((item, index) =>
                        index === groupIndex
                          ? {
                              ...item,
                              conditions: item.conditions.map((candidate, candidateIndex) =>
                                candidateIndex === conditionIndex ? next : candidate
                              )
                            }
                          : item
                      )
                    )
                  }
                  onRemove={() =>
                    setChildGroups((prev) =>
                      prev.map((item, index) =>
                        index === groupIndex
                          ? { ...item, conditions: item.conditions.filter((_, i) => i !== conditionIndex) }
                          : item
                      )
                    )
                  }
                />
              ))}
              <div className="row">
                <button
                  className="btn ghost"
                  onClick={() =>
                    setChildGroups((prev) =>
                      prev.map((item, index) =>
                        index === groupIndex ? { ...item, conditions: [...item.conditions, { ...EMPTY_CONDITION }] } : item
                      )
                    )
                  }
                >
                  Add Group Condition
                </button>
                <button
                  className="btn danger"
                  onClick={() => setChildGroups((prev) => prev.filter((_, index) => index !== groupIndex))}
                >
                  Remove Group
                </button>
              </div>
            </div>
          ))}
        </div>
        <button className="btn ghost" onClick={addChildGroup}>
          Add Nested Group
        </button>

        <h3>Sorting + Post Filter</h3>
        <div className="row">
          <input list="tv-fields" value={sortField} onChange={(event) => setSortField(event.target.value)} />
          <select value={sortDirection} onChange={(event) => setSortDirection(event.target.value as "asc" | "desc")}>
            <option value="desc">desc</option>
            <option value="asc">asc</option>
          </select>
        </div>
        <div className="row">
          <select
            value={postFilter.key}
            onChange={(event) =>
              setPostFilter((prev) => ({
                ...prev,
                key: event.target.value as PostFilter["key"]
              }))
            }
          >
            <option value="close_within_pct_52w_high">close within % of 52w high</option>
            <option value="rvol_gte">rvol greater/equal</option>
            <option value="adr_pct_gte">adr% greater/equal</option>
            <option value="gap_pct_gte">gap% greater/equal</option>
          </select>
          <input
            type="number"
            value={postFilter.value}
            onChange={(event) => setPostFilter((prev) => ({ ...prev, value: Number(event.target.value) }))}
          />
        </div>

        <button className="btn primary" onClick={() => createMutation.mutate(buildPayload())}>
          Save Preset
        </button>
      </div>

      <div className="card stack">
        <h2>Saved Presets</h2>
        {(presetsQuery.data ?? []).map((preset) => (
          <div key={preset.id} className="card">
            <div className="row" style={{ justifyContent: "space-between" }}>
              <strong>{preset.name}</strong>
              <button className="btn danger" onClick={() => deleteMutation.mutate(preset.id)}>
                Delete
              </button>
            </div>
            <p className="muted">{preset.description || "No description"}</p>
            <div className="mono muted">{preset.columns.slice(0, 8).join(", ")}</div>
          </div>
        ))}
      </div>
    </section>
  );
}

