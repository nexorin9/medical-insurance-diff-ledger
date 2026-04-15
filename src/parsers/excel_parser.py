"""Excel 格式数据解析器：支持 HIS 结算数据和医保回执数据"""
from datetime import date, datetime
from typing import Optional
from pathlib import Path

import openpyxl

from src.models import HisRecord, InsuranceRecord, PayStatus

# 复用 CSV 解析器中的字段别名和辅助函数
from src.parsers.csv_parser import (
    HIS_FIELD_ALIASES,
    INSURANCE_FIELD_ALIASES,
    _detect_field_mapping,
    _parse_date,
)


class HisExcelParser:
    """HIS Excel 数据解析器"""

    def parse(self, file_path: str | Path) -> list[HisRecord]:
        """
        解析 HIS Excel 文件（第一个 sheet）

        Args:
            file_path: Excel 文件路径

        Returns:
            List[HisRecord] 解析后的 HIS 记录列表
        """
        file_path = Path(file_path)

        # 打开 Excel 文件
        workbook = openpyxl.load_workbook(file_path, data_only=True)
        sheet = workbook.active  # 读取第一个 sheet

        # 获取表头
        header = []
        for cell in sheet[1]:
            header.append(str(cell.value) if cell.value is not None else "")

        field_mapping = _detect_field_mapping(header, HIS_FIELD_ALIASES)

        records = []
        for row_num, row in enumerate(sheet.iter_rows(min_row=2, values_only=True), start=2):
            # 跳过空行
            if not row or all(cell is None or str(cell).strip() == "" for cell in row):
                continue

            try:
                record = self._parse_row(list(row), field_mapping, row_num)
                if record:
                    records.append(record)
            except Exception:
                # 跳过解析失败的行
                continue

        workbook.close()
        return records

    def _parse_row(self, row: list, field_mapping: dict[str, int], row_num: int) -> Optional[HisRecord]:
        """解析单行数据"""
        def get_field(field_name: str) -> str:
            idx = field_mapping.get(field_name)
            if idx is None or idx >= len(row):
                return ""
            val = row[idx]
            if val is None:
                return ""
            return str(val).strip()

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


class InsuranceExcelParser:
    """医保回执 Excel 数据解析器"""

    def parse(self, file_path: str | Path) -> list[InsuranceRecord]:
        """
        解析医保回执 Excel 文件（第一个 sheet）

        Args:
            file_path: Excel 文件路径

        Returns:
            List[InsuranceRecord] 解析后的医保记录列表
        """
        file_path = Path(file_path)

        # 打开 Excel 文件
        workbook = openpyxl.load_workbook(file_path, data_only=True)
        sheet = workbook.active  # 读取第一个 sheet

        # 获取表头
        header = []
        for cell in sheet[1]:
            header.append(str(cell.value) if cell.value is not None else "")

        field_mapping = _detect_field_mapping(header, INSURANCE_FIELD_ALIASES)

        records = []
        for row_num, row in enumerate(sheet.iter_rows(min_row=2, values_only=True), start=2):
            # 跳过空行
            if not row or all(cell is None or str(cell).strip() == "" for cell in row):
                continue

            try:
                record = self._parse_row(list(row), field_mapping, row_num)
                if record:
                    records.append(record)
            except Exception:
                # 跳过解析失败的行
                continue

        workbook.close()
        return records

    def _parse_row(self, row: list, field_mapping: dict[str, int], row_num: int) -> Optional[InsuranceRecord]:
        """解析单行数据"""
        def get_field(field_name: str) -> str:
            idx = field_mapping.get(field_name)
            if idx is None or idx >= len(row):
                return ""
            val = row[idx]
            if val is None:
                return ""
            return str(val).strip()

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