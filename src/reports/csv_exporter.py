"""
CSV 差异清单导出器
导出字段与 HTML 明细表一致，编码 utf-8-sig（方便 Excel 打开）
"""
from pathlib import Path

from src.models import DiffReport


def export_diff_csv(diff_report: DiffReport, output_path: str | Path) -> None:
    """
    导出差异清单为 CSV 文件

    Args:
        diff_report: 差异检测结果
        output_path: 输出 CSV 文件路径
    """
    output_path = Path(output_path)
    lines = _build_csv_content(diff_report)
    output_path.write_text(lines, encoding="utf-8-sig")


def _build_csv_content(diff_report: DiffReport) -> str:
    """构建 CSV 内容"""
    # CSV 表头
    header = "序号,差异类型,HIS项目名称,医保项目名称,HIS值,医保值,建议"

    # 表头和空数据时返回仅有表头
    if not diff_report.diff_list:
        return header + "\n"

    rows = []
    for idx, diff in enumerate(diff_report.diff_list, start=1):
        diff_type_label = diff.diff_type.value if hasattr(diff.diff_type, 'value') else str(diff.diff_type)
        his_display = diff.his_value if diff.his_value else "（无记录）"
        ins_display = diff.insurance_value if diff.insurance_value else "（无记录）"
        suggestion = diff.suggestion if diff.suggestion else ""

        # CSV 转义：双引号包裹，内部双引号替换为两个双引号
        row = [
            str(idx),
            diff_type_label,
            _escape_csv(his_display),
            _escape_csv(ins_display),
            _escape_csv(diff.his_value) if diff.his_value else "",
            _escape_csv(diff.insurance_value) if diff.insurance_value else "",
            _escape_csv(suggestion),
        ]
        rows.append(",".join(row))

    return header + "\n" + "\n".join(rows)


def _escape_csv(value: str) -> str:
    """CSV 字段转义"""
    if not value:
        return ""
    # 如果包含逗号、双引号或换行符，需要用双引号包裹
    if "," in value or '"' in value or "\n" in value or "\r" in value:
        # 双引号替换为两个双引号
        value = value.replace('"', '""')
        return f'"{value}"'
    return value