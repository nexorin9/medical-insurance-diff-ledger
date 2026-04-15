"""数据模型定义：HIS结算记录、医保回执记录、差异结果"""
from dataclasses import dataclass, field
from datetime import date, datetime
from enum import Enum
from typing import Optional


class PayStatus(str, Enum):
    """医保给付状态"""
    PAYABLE = "可给付"
    NOT_PAYABLE = "不可给付"
    PRICE_LIMITED = "限价"


class DiffType(str, Enum):
    """差异类型"""
    UNMAPPABLE = "不可映射"
    PRICE_LIMIT_DIFF = "限价差"
    SPEC_DIFF = "规格差"
    QTY_DIFF = "数量差"
    MISSING = "缺失"


@dataclass
class HisRecord:
    """HIS结算记录"""
    id: str
    patient_id: str
    date: date
    item_code: str
    item_name: str
    category: str  # 药品/诊疗项/材料
    quantity: float
    unit_price: float
    total_price: float
    drg_code: Optional[str] = None


@dataclass
class InsuranceRecord:
    """医保回执记录"""
    id: str
    patient_id: str
    date: date
    item_code: str
    item_name: str
    category: str
    quantity: float
    unit_price: float
    reimburse_amount: float
    pay_status: PayStatus
    insurance_code: Optional[str] = None


@dataclass
class DiffResult:
    """单条差异结果"""
    his_record_id: str
    insurance_record_id: str
    diff_type: DiffType
    his_value: str
    insurance_value: str
    suggestion: str


@dataclass
class DiffSummary:
    """差异汇总统计"""
    total: int = 0
    unmappable: int = 0
    price_limit_diff: int = 0
    spec_diff: int = 0
    qty_diff: int = 0
    missing: int = 0


@dataclass
class DiffReport:
    """完整差异报表"""
    summary: DiffSummary
    diff_list: list[DiffResult] = field(default_factory=list)
    generated_at: datetime = field(default_factory=datetime.now)
