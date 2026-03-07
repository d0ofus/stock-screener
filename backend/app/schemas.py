from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, model_validator


LogicType = Literal["ALL", "ANY"]
OperatorType = Literal["eq", "ne", "gt", "gte", "lt", "lte", "between", "in"]


class FilterCondition(BaseModel):
    field: str
    op: OperatorType
    value: float | int | str | list[str] | list[float]
    value_to: float | int | str | None = None

    @model_validator(mode="after")
    def validate_between(self) -> "FilterCondition":
        if self.op == "between" and self.value_to is None:
            raise ValueError("between requires value_to")
        return self


class FilterGroup(BaseModel):
    logic: LogicType = "ALL"
    conditions: list[FilterCondition] = Field(default_factory=list)
    groups: list["FilterGroup"] = Field(default_factory=list)


class SortRule(BaseModel):
    field: str
    direction: Literal["asc", "desc"] = "desc"


class PostFilter(BaseModel):
    key: Literal["close_within_pct_52w_high", "rvol_gte", "adr_pct_gte", "gap_pct_gte"]
    value: float


class PresetBase(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    description: str | None = None
    universe: dict = Field(default_factory=lambda: {"market": "america", "include_etfs": False})
    columns: list[str] = Field(default_factory=lambda: ["ticker", "name", "exchange", "close", "volume"])
    filters: FilterGroup = Field(default_factory=FilterGroup)
    sorts: list[SortRule] = Field(default_factory=list)
    post_filters: list[PostFilter] = Field(default_factory=list)


class PresetCreate(PresetBase):
    pass


class PresetUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    universe: dict | None = None
    columns: list[str] | None = None
    filters: FilterGroup | None = None
    sorts: list[SortRule] | None = None
    post_filters: list[PostFilter] | None = None


class PresetOut(PresetBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    created_at: datetime
    updated_at: datetime


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class TokenResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    created_at: datetime


class RunScanRequest(BaseModel):
    preset_id: int
    force_refresh: bool = False


class BatchScanRequest(BaseModel):
    preset_ids: list[int] = Field(min_length=1)
    force_refresh: bool = False
    intersection_min_hits: int | None = None


class ScanRunOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    kind: str
    status: str
    preset_id: int | None
    preset_ids: list[int] | None
    started_at: datetime
    finished_at: datetime | None
    row_count: int
    progress: float
    error_message: str | None


class ScanResultsPage(BaseModel):
    scan_id: int
    status: str
    dataset: Literal["rows", "union", "intersection"]
    rows: list[dict]
    next_cursor: int | None
    total: int


class WatchlistCreate(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    notes: str | None = None


class WatchlistUpdate(BaseModel):
    name: str | None = None
    notes: str | None = None


class WatchlistItemCreate(BaseModel):
    ticker: str
    company_name: str | None = None
    exchange: str | None = None
    tags: list[str] = Field(default_factory=list)


class WatchlistItemBatchCreate(BaseModel):
    items: list[WatchlistItemCreate]


class WatchlistItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    ticker: str
    company_name: str | None
    exchange: str | None
    tags: list[str]
    created_at: datetime


class WatchlistOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    notes: str | None
    created_at: datetime
    updated_at: datetime
    items: list[WatchlistItemOut] = Field(default_factory=list)


class NoteCreate(BaseModel):
    ticker: str
    body: str = Field(min_length=1)


class NoteUpdate(BaseModel):
    body: str = Field(min_length=1)


class NoteOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    ticker: str
    body: str
    created_at: datetime
    updated_at: datetime


class AlertCreate(BaseModel):
    ticker: str
    rule_type: Literal["price_cross", "pct_change", "volume", "rvol"]
    threshold: float
    is_active: bool = True


class AlertUpdate(BaseModel):
    threshold: float | None = None
    is_active: bool | None = None


class AlertOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    ticker: str
    rule_type: str
    threshold: float
    is_active: bool
    created_at: datetime


class ExportRequest(BaseModel):
    scan_id: int | None = None
    preset_ids: list[int] | None = None
    mode: Literal["union", "intersection"] = "union"
    export_type: Literal["tickers_only", "tickers_name_exchange", "tickers_selected_columns"] = "tickers_only"
    columns: list[str] = Field(default_factory=list)
    intersection_min_hits: int | None = None


class ExportResponse(BaseModel):
    filename: str
    row_count: int
    csv: str
    clipboard_text: str


class TradingViewWatchlistSourceCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    url: str = Field(min_length=1, max_length=2048)
    target_watchlist_name: str = Field(min_length=1, max_length=128)
    is_enabled: bool = True


class TradingViewWatchlistSourceUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    url: str | None = Field(default=None, min_length=1, max_length=2048)
    target_watchlist_name: str | None = Field(default=None, min_length=1, max_length=128)
    is_enabled: bool | None = None


class TradingViewWatchlistSourceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    source_type: str
    name: str
    is_enabled: bool
    config_json: dict
    created_at: datetime
    updated_at: datetime


class TradingViewAlertEmailConfigIn(BaseModel):
    provider_type: Literal["webhook", "provider_api", "imap"] = "webhook"
    name: str = Field(min_length=1, max_length=255)
    is_enabled: bool = True
    sender_allowlist: list[str] = Field(default_factory=list)
    subject_contains: str = ""
    polling_enabled: bool = False


class TradingViewAlertEmailConfigOut(BaseModel):
    id: int | None
    source_type: str
    name: str
    is_enabled: bool
    provider_type: Literal["webhook", "provider_api", "imap"]
    sender_allowlist: list[str]
    subject_contains: str
    polling_enabled: bool
    created_at: datetime
    updated_at: datetime


class TradingViewIngestEmailRequest(BaseModel):
    payload: dict


class TradingViewSyncJobOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    source_id: int | None
    sync_type: str
    status: str
    filename: str | None
    items_total: int
    items_imported: int
    items_updated: int
    items_skipped: int
    items_duplicated: int
    items_failed: int
    error_message: str | None
    details_json: dict | None
    started_at: datetime | None
    finished_at: datetime | None
    created_at: datetime


class TradingViewAlertEventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    source: str
    source_id: int | None
    event_hash: str
    symbol: str | None
    message: str | None
    event_time: datetime | None
    sender: str | None
    subject: str | None
    content_type: str | None
    sync_job_id: int | None
    received_at: datetime
    created_at: datetime


class TradingViewAlertEventsPage(BaseModel):
    total: int
    limit: int
    offset: int
    rows: list[TradingViewAlertEventOut] = Field(default_factory=list)


FilterGroup.model_rebuild()
