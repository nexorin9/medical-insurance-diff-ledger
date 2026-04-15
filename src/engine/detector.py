"""
差异检测引擎：检测 HIS 结算记录与医保回执记录之间的差异
差异类型：UNMAPPABLE、PRICE_LIMIT_DIFF、SPEC_DIFF、QTY_DIFF、MISSING
"""
from typing import Optional
from src.models import (
    HisRecord,
    InsuranceRecord,
    DiffResult,
    DiffReport,
    DiffSummary,
    DiffType,
    PayStatus,
)
from src.engine.mapper import CodeMapper


class DiffDetector:
    """差异检测器"""

    def __init__(self, mapper: CodeMapper):
        """
        初始化检测器

        Args:
            mapper: 编码映射器实例
        """
        self.mapper = mapper

    def detect_diff(
        self,
        his_records: list[HisRecord],
        insurance_records: list[InsuranceRecord],
    ) -> DiffReport:
        """
        检测两条记录列表之间的差异

        Args:
            his_records: HIS结算记录列表
            insurance_records: 医保回执记录列表

        Returns:
            DiffReport，包含汇总统计和差异明细列表
        """
        # 按 patient_id + date + item_code 构建索引
        his_index = self._build_his_index(his_records)
        ins_index = self._build_insurance_index(insurance_records)

        all_keys = set(his_index.keys()) | set(ins_index.keys())
        diff_list: list[DiffResult] = []
        summary = DiffSummary()

        for key in sorted(all_keys):
            his_rec = his_index.get(key)
            ins_rec = ins_index.get(key)

            if his_rec is None and ins_rec is not None:
                # HIS缺失，医保有记录
                suggestion = f"请核查医保平台记录（患者{ins_rec.patient_id}，日期{ins_rec.date}，项目{ins_rec.item_name}）是否已同步至HIS系统"
                diff_list.append(self._make_diff_result(his_rec, ins_rec, DiffType.MISSING, suggestion))
                summary.missing += 1
            elif his_rec is not None and ins_rec is None:
                # 医保缺失，HIS有记录
                suggestion = f"请核查患者{his_rec.patient_id}于{his_rec.date}的{his_rec.item_name}是否已上传医保"
                diff_list.append(self._make_diff_result(his_rec, ins_rec, DiffType.MISSING, suggestion))
                summary.missing += 1
            elif his_rec is not None and ins_rec is not None:
                # 双方都有记录，检测具体差异
                diff_type, suggestion = self._classify_diff(his_rec, ins_rec)
                if diff_type is not None:
                    diff_list.append(self._make_diff_result(his_rec, ins_rec, diff_type, suggestion))
                    self._increment_summary(summary, diff_type)
            # 两者都None不可能发生

        summary.total = len(diff_list)
        return DiffReport(summary=summary, diff_list=diff_list)

    def _build_his_index(self, records: list[HisRecord]) -> dict[str, HisRecord]:
        """按 patient_id + date + item_code 构建 HIS 记录索引"""
        index: dict[str, HisRecord] = {}
        for rec in records:
            key = self._make_key(rec.patient_id, rec.date, rec.item_code)
            index[key] = rec
        return index

    def _build_insurance_index(self, records: list[InsuranceRecord]) -> dict[str, InsuranceRecord]:
        """按 patient_id + date + item_code 构建医保记录索引"""
        index: dict[str, InsuranceRecord] = {}
        for rec in records:
            key = self._make_key(rec.patient_id, rec.date, rec.item_code)
            index[key] = rec
        return index

    def _make_key(self, patient_id: str, date, item_code: str) -> str:
        """生成记录配对键"""
        date_str = date.isoformat() if hasattr(date, "isoformat") else str(date)
        return f"{patient_id}|{date_str}|{item_code}"

    def _classify_diff(self, his_rec: HisRecord, ins_rec: InsuranceRecord) -> tuple[DiffType, str]:
        """
        分类具体差异类型

        Returns:
            (差异类型, 建议文本)
        """
        # 查询映射表
        mapping = self.mapper.find_insurance_code(his_rec.item_code)

        if mapping is None:
            return DiffType.UNMAPPABLE, "该HIS项目在对照表中无对应医保编码，建议维护对照表或核实项目名称"

        # 检查给付状态
        pay_status_str = mapping.get("pay_status", "")
        if pay_status_str == "不可给付" or pay_status_str == PayStatus.NOT_PAYABLE.value:
            return DiffType.UNMAPPABLE, "该项目医保认定为不可给付，建议核查适应症或选择替代项目"

        # 检查限价差异
        if pay_status_str == "限价" or pay_status_str == PayStatus.PRICE_LIMITED.value:
            # 医保限价 vs HIS价格
            limit_price = mapping.get("limit_price")
            if limit_price is not None and his_rec.unit_price > float(limit_price):
                diff_amount = round(his_rec.unit_price - float(limit_price), 2)
                return DiffType.PRICE_LIMIT_DIFF, f"HIS单价超出限价{limit_price}元，差额{diff_amount}元，建议申请调整或选择同类低价品种"

        # 数量差异
        if abs(his_rec.quantity - ins_rec.quantity) > 0.001:
            qty_diff = round(his_rec.quantity - ins_rec.quantity, 3)
            return DiffType.QTY_DIFF, f"HIS数量{his_rec.quantity}与医保回执数量{ins_rec.quantity}不一致，差值{qty_diff}，建议核实计费数量"

        # 单价差异（可能是规格差）
        if abs(his_rec.unit_price - ins_rec.unit_price) > 0.001:
            # 尝试判断是否规格差异导致的单价不同
            if mapping.get("insurance_code"):
                # 有医保编码但单价不同，可能是规格包装差异
                return DiffType.SPEC_DIFF, f"HIS单价{his_rec.unit_price}元与医保回执单价{ins_rec.unit_price}元存在差异，可能为规格/包装差异，建议核对原始凭证"

        # 给付金额差异
        if abs(his_rec.total_price - ins_rec.reimburse_amount) > 0.01:
            diff_amount = round(his_rec.total_price - ins_rec.reimburse_amount, 2)
            return DiffType.PRICE_LIMIT_DIFF, f"HIS总价{his_rec.total_price}元与医保给付金额{ins_rec.reimburse_amount}元不符，差额{diff_amount}元"

        # 所有检查都通过，无实际差异
        return None, ""

    def _make_diff_result(
        self,
        his_rec: Optional[HisRecord],
        ins_rec: Optional[InsuranceRecord],
        diff_type: DiffType,
        suggestion: str = "",
    ) -> DiffResult:
        """构建 DiffResult"""
        if his_rec is None:
            his_id = ""
            his_val = "（HIS无记录）"
        else:
            his_id = his_rec.id
            his_val = f"{his_rec.item_name}({his_rec.item_code}) 数量{his_rec.quantity} 单价{his_rec.unit_price} 总价{his_rec.total_price}"

        if ins_rec is None:
            ins_id = ""
            ins_val = "（医保无记录）"
        else:
            ins_id = ins_rec.id
            ins_val = f"{ins_rec.item_name}({ins_rec.insurance_code or ins_rec.item_code}) 数量{ins_rec.quantity} 单价{ins_rec.unit_price} 给付{ins_rec.reimburse_amount}"

        return DiffResult(
            his_record_id=his_id,
            insurance_record_id=ins_id,
            diff_type=diff_type,
            his_value=his_val,
            insurance_value=ins_val,
            suggestion=suggestion,
        )

    def _increment_summary(self, summary: DiffSummary, diff_type: DiffType) -> None:
        """更新汇总计数"""
        if diff_type == DiffType.UNMAPPABLE:
            summary.unmappable += 1
        elif diff_type == DiffType.PRICE_LIMIT_DIFF:
            summary.price_limit_diff += 1
        elif diff_type == DiffType.SPEC_DIFF:
            summary.spec_diff += 1
        elif diff_type == DiffType.QTY_DIFF:
            summary.qty_diff += 1
        elif diff_type == DiffType.MISSING:
            summary.missing += 1


def detect_diff(
    his_records: list[HisRecord],
    insurance_records: list[InsuranceRecord],
    mapper: CodeMapper,
) -> DiffReport:
    """
    便捷函数：执行差异检测

    Args:
        his_records: HIS结算记录列表
        insurance_records: 医保回执记录列表
        mapper: 编码映射器

    Returns:
        DiffReport
    """
    detector = DiffDetector(mapper)
    return detector.detect_diff(his_records, insurance_records)
