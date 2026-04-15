"""CSV 格式数据解析器：支持 HIS 结算数据和医保回执数据"""
import csv
from datetime import date, datetime
from typing import Optional
from pathlib import Path

from src.models import HisRecord, InsuranceRecord, PayStatus


# HIS 字段名别名映射（兼容不同医院列名）
HIS_FIELD_ALIASES: dict[str, list[str]] = {
    "id": ["id", "记录id", "结算id", "流水号", "单据号"],
    "patient_id": ["patient_id", "patientid", "患者id", "患者ID", "社保卡号", "身份证号"],
    "date": ["date", "日期", "结算日期", "交易日期", "就诊日期"],
    "item_code": ["item_code", "itemcode", "项目编码", "商品编码", "诊疗编码", "药品编码"],
    "item_name": ["item_name", "itemname", "项目名称", "商品名称", "诊疗名称", "药品名称"],
    "category": ["category", "类别", "项目类别", "分类", "项目分类"],
    "quantity": ["quantity", "数量", "qty", "件数", "数量"],
    "unit_price": ["unit_price", "unitprice", "单价", "单价格", "价格"],
    "total_price": ["total_price", "totalprice", "总价格", "总金额", "金额", "费用"],
    "drg_code": ["drg_code", "drgcode", "drg", "DRG编码", "病组编码", "DRG代码"],
}

# 医保回执字段名别名映射
INSURANCE_FIELD_ALIASES: dict[str, list[str]] = {
    "id": ["id", "记录id", "结算id", "流水号", "单据号"],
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


def _detect_field_mapping(header: list[str], aliases: dict[str, list[str]]) -> dict[str, int]:
    """根据表头自动映射字段名到列索引"""
    mapping = {}
    header_lower = [h.strip().lower() for h in header]

    for field_name, alias_list in aliases.items():
        for alias in alias_list:
            alias_lower = alias.lower()
            if alias_lower in header_lower:
                idx = header_lower.index(alias_lower)
                mapping[field_name] = idx
                break
    return mapping


def _parse_date(date_str: str) -> date:
    """解析日期字符串"""
    if not date_str or date_str.strip() == "":
        return date.today()

    date_str = date_str.strip()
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

    # 如果都失败，返回今天
    return date.today()


def _detect_encoding(file_path: Path) -> str:
    """检测文件编码"""
    # 先尝试 utf-8
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            f.read(1024)
        return "utf-8"
    except UnicodeDecodeError:
        pass

    # 尝试 gbk
    try:
        with open(file_path, "r", encoding="gbk") as f:
            f.read(1024)
        return "gbk"
    except UnicodeDecodeError:
        pass

    # 尝试 utf-8-sig (BOM)
    try:
        with open(file_path, "r", encoding="utf-8-sig") as f:
            f.read(1024)
        return "utf-8-sig"
    except UnicodeDecodeError:
        pass

    # 默认返回 utf-8
    return "utf-8"


def _strip_bom(content: str) -> str:
    """移除 UTF-8 BOM"""
    if content.startswith("\ufeff"):
        return content[1:]
    return content


class HisCsvParser:
    """HIS CSV 数据解析器"""

    def parse(self, file_path: str | Path) -> list[HisRecord]:
        """
        解析 HIS CSV 文件

        Args:
            file_path: CSV 文件路径

        Returns:
            List[HisRecord] 解析后的 HIS 记录列表
        """
        file_path = Path(file_path)

        # 检测编码
        encoding = _detect_encoding(file_path)

        # 读取文件
        with open(file_path, "r", encoding=encoding) as f:
            content = f.read()

        # 移除 BOM
        content = _strip_bom(content)

        # 解析 CSV
        lines = content.splitlines()
        if len(lines) < 2:
            return []

        reader = csv.reader(lines)
        header = next(reader)
        field_mapping = _detect_field_mapping(header, HIS_FIELD_ALIASES)

        records = []
        for row_num, row in enumerate(reader, start=2):
            if not row or all(cell.strip() == "" for cell in row):
                continue  # 跳过空行

            try:
                record = self._parse_row(row, field_mapping, row_num)
                if record:
                    records.append(record)
            except Exception:
                # 跳过解析失败的行
                continue

        return records

    def _parse_row(self, row: list[str], field_mapping: dict[str, int], row_num: int) -> Optional[HisRecord]:
        """解析单行数据"""
        def get_field(field_name: str) -> str:
            idx = field_mapping.get(field_name)
            if idx is None or idx >= len(row):
                return ""
            return row[idx].strip()

        # 解析数量和价格字段
        try:
            quantity = float(get_field("quantity")) if get_field("quantity") else 0.0
        except ValueError:
            quantity = 0.0

        try:
            unit_price = float(get_field("unit_price")) if get_field("unit_price") else 0.0
        except ValueError:
            unit_price = 0.0

        try:
            total_price = float(get_field("total_price")) if get_field("total_price") else 0.0
        except ValueError:
            total_price = 0.0

        return HisRecord(
            id=get_field("id"),
            patient_id=get_field("patient_id"),
            date=_parse_date(get_field("date")),
            item_code=get_field("item_code"),
            item_name=get_field("item_name"),
            category=get_field("category"),
            quantity=quantity,
            unit_price=unit_price,
            total_price=total_price,
            drg_code=get_field("drg_code") or None,
        )


class InsuranceCsvParser:
    """医保回执 CSV 数据解析器"""

    def parse(self, file_path: str | Path) -> list[InsuranceRecord]:
        """
        解析医保回执 CSV 文件

        Args:
            file_path: CSV 文件路径

        Returns:
            List[InsuranceRecord] 解析后的医保记录列表
        """
        file_path = Path(file_path)

        # 检测编码
        encoding = _detect_encoding(file_path)

        # 读取文件
        with open(file_path, "r", encoding=encoding) as f:
            content = f.read()

        # 移除 BOM
        content = _strip_bom(content)

        # 解析 CSV
        lines = content.splitlines()
        if len(lines) < 2:
            return []

        reader = csv.reader(lines)
        header = next(reader)
        field_mapping = _detect_field_mapping(header, INSURANCE_FIELD_ALIASES)

        records = []
        for row_num, row in enumerate(reader, start=2):
            if not row or all(cell.strip() == "" for cell in row):
                continue  # 跳过空行

            try:
                record = self._parse_row(row, field_mapping, row_num)
                if record:
                    records.append(record)
            except Exception:
                # 跳过解析失败的行
                continue

        return records

    def _parse_row(self, row: list[str], field_mapping: dict[str, int], row_num: int) -> Optional[InsuranceRecord]:
        """解析单行数据"""
        def get_field(field_name: str) -> str:
            idx = field_mapping.get(field_name)
            if idx is None or idx >= len(row):
                return ""
            return row[idx].strip()

        # 解析数量和价格字段
        try:
            quantity = float(get_field("quantity")) if get_field("quantity") else 0.0
        except ValueError:
            quantity = 0.0

        try:
            unit_price = float(get_field("unit_price")) if get_field("unit_price") else 0.0
        except ValueError:
            unit_price = 0.0

        try:
            reimburse_amount = float(get_field("reimburse_amount")) if get_field("reimburse_amount") else 0.0
        except ValueError:
            reimburse_amount = 0.0

        # 解析给付状态
        pay_status_str = get_field("pay_status")
        try:
            pay_status = PayStatus(pay_status_str)
        except ValueError:
            # 尝试模糊匹配
            if "可给付" in pay_status_str or "给付" in pay_status_str:
                pay_status = PayStatus.PAYABLE
            elif "不可" in pay_status_str or "不给付" in pay_status_str:
                pay_status = PayStatus.NOT_PAYABLE
            elif "限价" in pay_status_str:
                pay_status = PayStatus.PRICE_LIMITED
            else:
                pay_status = PayStatus.PAYABLE  # 默认

        return InsuranceRecord(
            id=get_field("id"),
            patient_id=get_field("patient_id"),
            date=_parse_date(get_field("date")),
            item_code=get_field("item_code"),
            item_name=get_field("item_name"),
            category=get_field("category"),
            quantity=quantity,
            unit_price=unit_price,
            reimburse_amount=reimburse_amount,
            pay_status=pay_status,
            insurance_code=get_field("insurance_code") or None,
        )