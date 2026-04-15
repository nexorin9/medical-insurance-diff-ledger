"""
申诉材料草稿生成器：生成差异枚举台账的申诉材料文本
纯模板填充，不用 LLM
"""
from datetime import datetime
from typing import TextIO
import sys

from src.models import DiffReport, DiffResult, DiffType


# 申诉材料模板
APPEAL_TEMPLATE = """{hospital_name}
差异枚举台账申诉材料
生成时间：{generated_at}
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

一、差异汇总

经核查，本期共发现差异记录 {total} 条，明细如下：

  不可映射：{unmappable} 条
  限价差异：{price_limit_diff} 条
  规格差异：{spec_diff} 条
  数量差异：{qty_diff} 条
  记录缺失：{missing} 条

二、差异明细

{diff_table}

三、核查说明

上述差异项经初步核查，存在以下可能原因：

{analysis_notes}

四、建议复议

请相关部门核实上述差异项，如有异议请在5个工作日内提交补充材料。

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
经手人：__________________
复核人：__________________
日期：____年____月____日
"""


def generate_appeal_letter(diff_report: DiffReport, hospital_name: str) -> str:
    """
    生成申诉材料文本

    Args:
        diff_report: 差异报表
        hospital_name: 医院名称

    Returns:
        格式化的申诉材料文本
    """
    summary = diff_report.summary
    generated_at = diff_report.generated_at.strftime("%Y-%m-%d %H:%M:%S")

    # 生成差异明细表格
    diff_table = generate_diff_list_table(diff_report.diff_list)

    # 生成核查说明
    analysis_notes = _generate_analysis_notes(diff_report.diff_list)

    return APPEAL_TEMPLATE.format(
        hospital_name=hospital_name,
        generated_at=generated_at,
        total=summary.total,
        unmappable=summary.unmappable,
        price_limit_diff=summary.price_limit_diff,
        spec_diff=summary.spec_diff,
        qty_diff=summary.qty_diff,
        missing=summary.missing,
        diff_table=diff_table,
        analysis_notes=analysis_notes,
    )


def generate_diff_list_table(diff_list: list[DiffResult]) -> str:
    """
    生成格式化差异清单表格

    Args:
        diff_list: 差异结果列表

    Returns:
        格式化的差异清单表格文本
    """
    if not diff_list:
        return "（无差异记录）"

    # 表头
    header = (
        f"{'序号':^4} │ {'差异类型':^10} │ {'HIS项目':^20} │ "
        f"{'医保项目':^20} │ {'差异描述':^30} │ {'建议':^20}\n"
        f"{'─'*4:─<4} ┼ {'─'*10:─<10} ┼ {'─'*20:─<20} ┼ "
        f"{'─'*20:─<20} ┼ {'─'*30:─<30} ┼ {'─'*20:─<20}"
    )

    rows = []
    for i, diff in enumerate(diff_list, 1):
        # 截断过长的文本
        his_value = _truncate(diff.his_value, 18)
        ins_value = _truncate(diff.insurance_value, 18)
        suggestion = _truncate(diff.suggestion, 18)
        diff_desc = _make_diff_desc(diff)

        row = (
            f"{i:^4} │ {diff.diff_type.value:^10} │ {his_value:^20} │ "
            f"{ins_value:^20} │ {diff_desc:^30} │ {suggestion:^20}"
        )
        rows.append(row)

    return header + "\n" + "\n".join(rows)


def _truncate(text: str, max_len: int) -> str:
    """截断文本到最大长度"""
    if len(text) <= max_len:
        return text
    return text[: max_len - 2] + ".."


def _make_diff_desc(diff: DiffResult) -> str:
    """生成差异描述"""
    if diff.diff_type == DiffType.UNMAPPABLE:
        return "项目在对照表中无对应"
    elif diff.diff_type == DiffType.PRICE_LIMIT_DIFF:
        return "超出医保限价"
    elif diff.diff_type == DiffType.SPEC_DIFF:
        return "规格/包装存在差异"
    elif diff.diff_type == DiffType.QTY_DIFF:
        return "数量不一致"
    elif diff.diff_type == DiffType.MISSING:
        return "记录缺失"
    return "其他差异"


def _generate_analysis_notes(diff_list: list[DiffResult]) -> str:
    """生成核查说明"""
    if not diff_list:
        return "本次核查未发现明显差异，建议持续监测。"

    # 按差异类型分组统计
    by_type: dict[DiffType, list[DiffResult]] = {}
    for diff in diff_list:
        by_type.setdefault(diff.diff_type, []).append(diff)

    notes = []
    for diff_type in DiffType:
        items = by_type.get(diff_type, [])
        if not items:
            continue

        if diff_type == DiffType.UNMAPPABLE:
            notes.append(f"1. 不可映射项目共 {len(items)} 项，可能原因：对照表未维护该项目或项目名称与医保目录存在差异。")
        elif diff_type == DiffType.PRICE_LIMIT_DIFF:
            notes.append(f"2. 限价差异项目共 {len(items)} 项，建议核查医院定价是否超出医保最高限价。")
        elif diff_type == DiffType.SPEC_DIFF:
            notes.append(f"3. 规格差异项目共 {len(items)} 项，可能为同一药品不同规格包装导致。")
        elif diff_type == DiffType.QTY_DIFF:
            notes.append(f"4. 数量差异项目共 {len(items)} 项，建议核查计费数量与医保回执是否一致。")
        elif diff_type == DiffType.MISSING:
            notes.append(f"5. 记录缺失项目共 {len(items)} 项，建议核查数据同步环节是否存在延迟或遗漏。")

    if not notes:
        notes = ["本次核查未发现明显差异，建议持续监测。"]

    return "\n".join(notes) + "\n\n如有疑问，请联系信息系统管理部门提供原始数据支持。"


def write_appeal_letter(diff_report: DiffReport, hospital_name: str, output_path: str) -> None:
    """
    生成申诉材料并写入文件

    Args:
        diff_report: 差异报表
        hospital_name: 医院名称
        output_path: 输出文件路径
    """
    content = generate_appeal_letter(diff_report, hospital_name)
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(content)
