# reports
from pathlib import Path

from src.reports.html_reporter import generate_html_report
from src.reports.csv_exporter import export_diff_csv


def generate_all_reports(
    diff_report,
    output_dir: str | Path,
    hospital_name: str = "某医院",
) -> dict[str, Path]:
    """
    统一报表生成入口，同时生成 HTML、CSV 和申诉材料

    Args:
        diff_report: 差异检测结果（DiffReport）
        output_dir: 输出目录路径
        hospital_name: 医院名称（用于申诉材料）

    Returns:
        生成的报表文件路径字典 {type: path}
    """
    from src.engine.appeal_generator import write_appeal_letter

    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    results = {}

    # 生成 HTML 报表
    html_path = output_dir / "diff_report.html"
    generate_html_report(diff_report, html_path)
    results["html"] = html_path

    # 生成 CSV 清单
    csv_path = output_dir / "diff_list.csv"
    export_diff_csv(diff_report, csv_path)
    results["csv"] = csv_path

    # 生成申诉材料
    appeal_path = output_dir / "appeal_letter.txt"
    write_appeal_letter(diff_report, hospital_name, appeal_path)
    results["appeal"] = appeal_path

    return results


__all__ = [
    "generate_html_report",
    "export_diff_csv",
    "generate_all_reports",
]