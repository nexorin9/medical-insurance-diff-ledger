"""JSON 格式数据解析器：支持 HIS 结算数据和医保回执数据"""
import json
from datetime import date, datetime
from pathlib import Path
from typing import Any, Optional, Union

from src.models import HisRecord, InsuranceRecord, PayStatus


# JSON 字段名别名映射（兼容不同医院字段名）
HIS_FIELD_ALIASES: dict[str, list[str]] = {
    "id": ["id", "record_id", "结算id", "流水号", "单据号"],
    "patient_id": ["patient_id", "patientid", "患者id", "患者ID", "社保卡号", "身份证号"],
    "date": ["date", "日期", "结算日期", "交易日期", "就诊日期"],
    "item_code": ["item_code", "itemcode", "项目编码", "商品编码", "诊疗编码", "药品编码"],
    "item_name": ["item_name", "itemname", "项目名称", "商品名称", "诊疗名称", "药品名称"],
    "category": ["category", "类别", "项目类别", "分类", "项目分类"],
    "quantity": ["quantity", "数量", "qty", "件数"],
    "unit_price": ["unit_price", "unitprice", "单价", "单价格", "价格"],
    "total_price": ["total_price", "totalprice", "总价格", "总金额", "金额", "费用"],
    "drg_code": ["drg_code", "drgcode", "drg", "DRG编码", "病组编码", "DRG代码"],
}

INSURANCE_FIELD_ALIASES: dict[str, list[str]] = {
    "id": ["id", "record_id", "结算id", "流水号", "单据号"],
    "patient_id": ["patient_id", "patientid", "患者id", "患者ID", "社保卡号", "身份证号"],
    "date": ["date", "日期", "结算日期", "交易日期", "就诊日期"],
    "item_code": ["item_code", "itemcode", "项目编码", "商品编码", "诊疗编码", "药品编码", "医保编码"],
    "item_name": ["item_name", "itemname", "项目名称", "商品名称", "诊疗名称", "药品名称"],
    "category": ["category", "类别", "项目类别", "分类", "项目分类"],
    "quantity": ["quantity", "数量", "qty", "件数"],
    "unit_price": ["unit_price", "unitprice", "单价", "单价格", "价格"],
    "reimburse_amount": ["reimburse_amount", "reimburseamount", "报销金额", "医保支付", "给付金额", "补偿金额"],
    "pay_status": ["pay_status", "paystatus", "给付状态", "支付状态", "状态", "医保状态"],
    "insurance_code": ["insurance_code", "insurancecode", "医保编码", "编码"],
}


def _detect_field_mapping(data: dict, aliases: dict[str, list[str]]) -> dict[str, str]:
    """根据 JSON 数据键名自动映射字段名"""
    mapping = {}
    data_keys_lower = {k.lower(): k for k in data.keys()}

    for field_name, alias_list in aliases.items():
        for alias in alias_list:
            alias_lower = alias.lower()
            if alias_lower in data_keys_lower:
                mapping[field_name] = data_keys_lower[alias_lower]
                break
    return mapping


def _parse_date(date_str: Union[str, None]) -> date:
    """解析日期字符串"""
    if not date_str or str(date_str).strip() == "":
        return date.today()

    date_str = str(date_str).strip()

    # 处理 ISO 格式
    if "T" in date_str:
        try:
            return datetime.fromisoformat(date_str.replace("Z", "+00:00")).date()
        except ValueError:
            pass

    formats = [
        "%Y-%m-%d",
        "%Y/%m/%d",
        "%Y%m%d",
        "%d/%m/%Y",
        "%d-%m-%Y",
        "%Y-%m-%d %H:%M:%S",
        "%Y/%m/%d %H:%M:%S",
    ]

    for fmt in formats:
        try:
            return datetime.strptime(date_str, fmt).date()
        except ValueError:
            continue

    return date.today()


def _load_json_data(file_path: Path) -> Any:
    """加载 JSON 文件，支持多种格式"""
    # 检测编码
    for encoding in ["utf-8", "utf-8-sig", "gbk"]:
        try:
            with open(file_path, "r", encoding=encoding) as f:
                return json.load(f)
        except (UnicodeDecodeError, json.JSONDecodeError):
            continue

    raise ValueError(f"无法解析 JSON 文件: {file_path}")


def _extract_records(data: Any) -> list:
    """从 JSON 数据中提取记录列表"""
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        # 尝试常见包装字段
        for key in ["records", "data", "items", "his_records", "insurance_records", "list"]:
            if key in data and isinstance(data[key], list):
                return data[key]
        # 如果是单条记录
        return [data]
    return []


def _get_nested_value(record: dict, field_name: str, aliases: dict[str, list[str]]) -> Any:
    """从记录中获取字段值，支持嵌套和别名"""
    # 先尝试直接使用 field_name
    if field_name in record:
        return record[field_name]

    # 尝试别名
    alias_list = aliases.get(field_name, [])
    for alias in alias_list:
        if alias in record:
            return record[alias]

    # 尝试不区分大小写
    record_lower = {k.lower(): v for k, v in record.items()}
    if field_name.lower() in record_lower:
        return record_lower[field_name.lower()]
    for alias in alias_list:
        if alias.lower() in record_lower:
            return record_lower[alias.lower()]

    return None


class HisJsonParser:
    """HIS JSON 数据解析器"""

    def parse(self, file_path: str | Path) -> list[HisRecord]:
        """
        解析 HIS JSON 文件

        Args:
            file_path: JSON 文件路径

        Returns:
            List[HisRecord] 解析后的 HIS 记录列表
        """
        file_path = Path(file_path)
        data = _load_json_data(file_path)
        raw_records = _extract_records(data)

        records = []
        for idx, raw in enumerate(raw_records, start=1):
            if not isinstance(raw, dict):
                continue

            try:
                record = self._parse_record(raw, idx)
                if record:
                    records.append(record)
            except Exception:
                continue

        return records

    def _parse_record(self, raw: dict, idx: int) -> Optional[HisRecord]:
        """解析单条记录"""
        # 解析数量和价格字段
        try:
            quantity = float(_get_nested_value(raw, "quantity", HIS_FIELD_ALIASES) or 0)
        except (ValueError, TypeError):
            quantity = 0.0

        try:
            unit_price = float(_get_nested_value(raw, "unit_price", HIS_FIELD_ALIASES) or 0)
        except (ValueError, TypeError):
            unit_price = 0.0

        try:
            total_price = float(_get_nested_value(raw, "total_price", HIS_FIELD_ALIASES) or 0)
        except (ValueError, TypeError):
            total_price = 0.0

        return HisRecord(
            id=str(_get_nested_value(raw, "id", HIS_FIELD_ALIASES) or f"his_{idx}"),
            patient_id=str(_get_nested_value(raw, "patient_id", HIS_FIELD_ALIASES) or ""),
            date=_parse_date(_get_nested_value(raw, "date", HIS_FIELD_ALIASES)),
            item_code=str(_get_nested_value(raw, "item_code", HIS_FIELD_ALIASES) or ""),
            item_name=str(_get_nested_value(raw, "item_name", HIS_FIELD_ALIASES) or ""),
            category=str(_get_nested_value(raw, "category", HIS_FIELD_ALIASES) or ""),
            quantity=quantity,
            unit_price=unit_price,
            total_price=total_price,
            drg_code=_get_nested_value(raw, "drg_code", HIS_FIELD_ALIASES),
        )


class InsuranceJsonParser:
    """医保回执 JSON 数据解析器"""

    def parse(self, file_path: str | Path) -> list[InsuranceRecord]:
        """
        解析医保回执 JSON 文件

        Args:
            file_path: JSON 文件路径

        Returns:
            List[InsuranceRecord] 解析后的医保记录列表
        """
        file_path = Path(file_path)
        data = _load_json_data(file_path)
        raw_records = _extract_records(data)

        records = []
        for idx, raw in enumerate(raw_records, start=1):
            if not isinstance(raw, dict):
                continue

            try:
                record = self._parse_record(raw, idx)
                if record:
                    records.append(record)
            except Exception:
                continue

        return records

    def _parse_record(self, raw: dict, idx: int) -> Optional[InsuranceRecord]:
        """解析单条记录"""
        # 解析数量和价格字段
        try:
            quantity = float(_get_nested_value(raw, "quantity", INSURANCE_FIELD_ALIASES) or 0)
        except (ValueError, TypeError):
            quantity = 0.0

        try:
            unit_price = float(_get_nested_value(raw, "unit_price", INSURANCE_FIELD_ALIASES) or 0)
        except (ValueError, TypeError):
            unit_price = 0.0

        try:
            reimburse_amount = float(_get_nested_value(raw, "reimburse_amount", INSURANCE_FIELD_ALIASES) or 0)
        except (ValueError, TypeError):
            reimburse_amount = 0.0

        # 解析给付状态
        pay_status_str = str(_get_nested_value(raw, "pay_status", INSURANCE_FIELD_ALIASES) or "")
        try:
            pay_status = PayStatus(pay_status_str)
        except ValueError:
            if "可给付" in pay_status_str or "给付" in pay_status_str:
                pay_status = PayStatus.PAYABLE
            elif "不可" in pay_status_str or "不给付" in pay_status_str:
                pay_status = PayStatus.NOT_PAYABLE
            elif "限价" in pay_status_str:
                pay_status = PayStatus.PRICE_LIMITED
            else:
                pay_status = PayStatus.PAYABLE  # 默认

        return InsuranceRecord(
            id=str(_get_nested_value(raw, "id", INSURANCE_FIELD_ALIASES) or f"ins_{idx}"),
            patient_id=str(_get_nested_value(raw, "patient_id", INSURANCE_FIELD_ALIASES) or ""),
            date=_parse_date(_get_nested_value(raw, "date", INSURANCE_FIELD_ALIASES)),
            item_code=str(_get_nested_value(raw, "item_code", INSURANCE_FIELD_ALIASES) or ""),
            item_name=str(_get_nested_value(raw, "item_name", INSURANCE_FIELD_ALIASES) or ""),
            category=str(_get_nested_value(raw, "category", INSURANCE_FIELD_ALIASES) or ""),
            quantity=quantity,
            unit_price=unit_price,
            reimburse_amount=reimburse_amount,
            pay_status=pay_status,
            insurance_code=_get_nested_value(raw, "insurance_code", INSURANCE_FIELD_ALIASES),
        )