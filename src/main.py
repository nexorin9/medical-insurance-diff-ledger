"""
医保结算差异枚举台账 - CLI 主入口
支持子命令：import-his、import-insurance、detect、report
"""
import argparse
import json
import sys
from pathlib import Path

from src.parsers.factory import unified_parse
from src.mapping_table import load_mapping_table
from src.engine.detector import DiffDetector
from src.engine.mapper import CodeMapper
from src.models import DiffReport


def cmd_import_his(args: argparse.Namespace) -> None:
    """导入 HIS 结算数据"""
    input_path = Path(args.input)
    if not input_path.exists():
        print(f"错误：文件不存在 {input_path}", file=sys.stderr)
        sys.exit(1)

    record_format = args.format if args.format != "auto" else None
    if record_format:
        print(f"正在以 {record_format} 格式解析 HIS 数据: {input_path}")
    else:
        print(f"正在自动检测格式并解析 HIS 数据: {input_path}")

    try:
        records = unified_parse(input_path, "his")
        print(f"成功解析 {len(records)} 条 HIS 记录")

        # 保存为 JSON 中间结果
        output_dir = Path(args.output_dir) if args.output_dir else input_path.parent
        output_dir.mkdir(parents=True, exist_ok=True)
        output_path = output_dir / "his_parsed.json"

        # 序列化为可 JSON 序列化的格式
        data = []
        for rec in records:
            data.append({
                "id": rec.id,
                "patient_id": rec.patient_id,
                "date": rec.date.isoformat() if hasattr(rec.date, "isoformat") else str(rec.date),
                "item_code": rec.item_code,
                "item_name": rec.item_name,
                "category": rec.category,
                "quantity": rec.quantity,
                "unit_price": rec.unit_price,
                "total_price": rec.total_price,
                "drg_code": rec.drg_code,
            })

        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

        print(f"HIS 数据已保存至: {output_path}")
    except Exception as e:
        print(f"解析失败: {e}", file=sys.stderr)
        sys.exit(1)


def cmd_import_insurance(args: argparse.Namespace) -> None:
    """导入医保回执数据"""
    input_path = Path(args.input)
    if not input_path.exists():
        print(f"错误：文件不存在 {input_path}", file=sys.stderr)
        sys.exit(1)

    record_format = args.format if args.format != "auto" else None
    if record_format:
        print(f"正在以 {record_format} 格式解析医保回执数据: {input_path}")
    else:
        print(f"正在自动检测格式并解析医保回执数据: {input_path}")

    try:
        records = unified_parse(input_path, "insurance")
        print(f"成功解析 {len(records)} 条医保记录")

        # 保存为 JSON 中间结果
        output_dir = Path(args.output_dir) if args.output_dir else input_path.parent
        output_dir.mkdir(parents=True, exist_ok=True)
        output_path = output_dir / "insurance_parsed.json"

        # 序列化为可 JSON 序列化的格式
        data = []
        for rec in records:
            data.append({
                "id": rec.id,
                "patient_id": rec.patient_id,
                "date": rec.date.isoformat() if hasattr(rec.date, "isoformat") else str(rec.date),
                "item_code": rec.item_code,
                "item_name": rec.item_name,
                "category": rec.category,
                "quantity": rec.quantity,
                "unit_price": rec.unit_price,
                "reimburse_amount": rec.reimburse_amount,
                "pay_status": rec.pay_status.value if hasattr(rec.pay_status, "value") else str(rec.pay_status),
                "insurance_code": rec.insurance_code,
            })

        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

        print(f"医保数据已保存至: {output_path}")
    except Exception as e:
        print(f"解析失败: {e}", file=sys.stderr)
        sys.exit(1)


def cmd_detect(args: argparse.Namespace) -> None:
    """执行差异检测"""
    his_path = Path(args.his)
    insurance_path = Path(args.insurance)
    mapping_path = Path(args.mapping)

    if not his_path.exists():
        print(f"错误：HIS 文件不存在 {his_path}", file=sys.stderr)
        sys.exit(1)
    if not insurance_path.exists():
        print(f"错误：医保文件不存在 {insurance_path}", file=sys.stderr)
        sys.exit(1)
    if not mapping_path.exists():
        print(f"错误：对照表文件不存在 {mapping_path}", file=sys.stderr)
        sys.exit(1)

    if args.verbose:
        print(f"正在加载 HIS 数据: {his_path}")
    his_records = unified_parse(his_path, "his")
    print(f"加载 HIS 记录: {len(his_records)} 条")

    if args.verbose:
        print(f"正在加载医保数据: {insurance_path}")
    insurance_records = unified_parse(insurance_path, "insurance")
    print(f"加载医保记录: {len(insurance_records)} 条")

    if args.verbose:
        print(f"正在加载对照表: {mapping_path}")
    mapping_table = load_mapping_table(mapping_path)
    mapper = CodeMapper(mapping_table)
    print(f"加载对照表条目: {len(mapping_table.get_all())} 条")

    if args.verbose:
        print("正在执行差异检测...")
    detector = DiffDetector(mapper)
    diff_report = detector.detect_diff(his_records, insurance_records)

    summary = diff_report.summary
    print(f"\n差异检测完成:")
    print(f"  总差异数: {summary.total}")
    print(f"  不可映射: {summary.unmappable}")
    print(f"  限价差异: {summary.price_limit_diff}")
    print(f"  规格差异: {summary.spec_diff}")
    print(f"  数量差异: {summary.qty_diff}")
    print(f"  记录缺失: {summary.missing}")

    # 保存差异报告
    output_dir = Path(args.output_dir) if args.output_dir else Path.cwd()
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / "diff_report.json"

    # 序列化为可 JSON 序列化的格式
    report_data = _serialize_diff_report(diff_report)
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(report_data, f, ensure_ascii=False, indent=2)

    print(f"\n差异报告已保存至: {output_path}")


def cmd_report(args: argparse.Namespace) -> None:
    """生成报表"""
    diff_path = Path(args.diff)
    if not diff_path.exists():
        print(f"错误：差异报告文件不存在 {diff_path}", file=sys.stderr)
        sys.exit(1)

    output_dir = Path(args.output_dir) if args.output_dir else Path.cwd()
    output_dir.mkdir(parents=True, exist_ok=True)

    # 加载差异报告
    with open(diff_path, "r", encoding="utf-8") as f:
        report_data = json.load(f)

    diff_report = _deserialize_diff_report(report_data)

    report_format = args.format
    if report_format == "all" or report_format == "html":
        if args.verbose:
            print("正在生成 HTML 报表...")
        from src.reports.html_reporter import generate_html_report
        html_path = output_dir / "diff_report.html"
        generate_html_report(diff_report, html_path)
        print(f"HTML 报表已生成: {html_path}")

    if report_format == "all" or report_format == "csv":
        if args.verbose:
            print("正在生成 CSV 清单...")
        from src.reports.csv_exporter import export_diff_csv
        csv_path = output_dir / "diff_list.csv"
        export_diff_csv(diff_report, csv_path)
        print(f"CSV 清单已生成: {csv_path}")

    if report_format == "all" or report_format == "txt":
        if args.verbose:
            print("正在生成申诉材料...")
        from src.engine.appeal_generator import write_appeal_letter
        hospital_name = args.hospital_name if args.hospital_name else "某医院"
        txt_path = output_dir / "appeal_letter.txt"
        write_appeal_letter(diff_report, hospital_name, txt_path)
        print(f"申诉材料已生成: {txt_path}")


def cmd_run_all(args: argparse.Namespace) -> None:
    """一键执行模式：导入-检测-报告全流程"""
    # 确定数据文件路径
    his_path = Path(args.his_data)
    insurance_path = Path(args.insurance_data)
    mapping_path = Path(args.mapping_table)

    # 确定输出目录
    output_dir = Path(args.output_dir) if args.output_dir else Path.cwd()
    output_dir.mkdir(parents=True, exist_ok=True)

    hospital_name = args.hospital_name if args.hospital_name else "某医院"

    # Step 1: 导入 HIS 数据
    if args.verbose:
        print(f"步骤 1/3: 导入 HIS 数据 {his_path}")
    if not his_path.exists():
        print(f"错误：HIS 文件不存在 {his_path}", file=sys.stderr)
        sys.exit(1)
    his_records = unified_parse(his_path, "his")
    print(f"  HIS 记录加载: {len(his_records)} 条")

    # Step 2: 导入医保数据
    if args.verbose:
        print(f"步骤 2/3: 导入医保数据 {insurance_path}")
    if not insurance_path.exists():
        print(f"错误：医保文件不存在 {insurance_path}", file=sys.stderr)
        sys.exit(1)
    insurance_records = unified_parse(insurance_path, "insurance")
    print(f"  医保记录加载: {len(insurance_records)} 条")

    # Step 3: 加载对照表
    if args.verbose:
        print(f"步骤 3/3: 加载对照表 {mapping_path}")
    if not mapping_path.exists():
        print(f"错误：对照表文件不存在 {mapping_path}", file=sys.stderr)
        sys.exit(1)
    mapping_table = load_mapping_table(str(mapping_path))
    print(f"  对照表条目: {len(mapping_table.get_all())} 条")

    # Step 4: 执行差异检测
    if args.verbose:
        print("执行差异检测...")
    mapper = CodeMapper(mapping_table)
    detector = DiffDetector(mapper)
    diff_report = detector.detect_diff(his_records, insurance_records)

    summary = diff_report.summary
    print(f"\n差异检测完成:")
    print(f"  总差异数: {summary.total}")
    print(f"  不可映射: {summary.unmappable}")
    print(f"  限价差异: {summary.price_limit_diff}")
    print(f"  规格差异: {summary.spec_diff}")
    print(f"  数量差异: {summary.qty_diff}")
    print(f"  记录缺失: {summary.missing}")

    # Step 5: 保存 diff_report.json
    diff_report_json_path = output_dir / "diff_report.json"
    report_data = _serialize_diff_report(diff_report)
    with open(diff_report_json_path, "w", encoding="utf-8") as f:
        json.dump(report_data, f, ensure_ascii=False, indent=2)
    print(f"\n中间结果已保存: {diff_report_json_path}")

    # Step 6: 生成 HTML 报表
    if args.verbose:
        print("生成 HTML 报表...")
    from src.reports.html_reporter import generate_html_report
    html_path = output_dir / "html_report.html"
    generate_html_report(diff_report, html_path)
    print(f"HTML 报表已生成: {html_path}")

    # Step 7: 生成 CSV 清单
    if args.verbose:
        print("生成 CSV 清单...")
    from src.reports.csv_exporter import export_diff_csv
    csv_path = output_dir / "diff_list.csv"
    export_diff_csv(diff_report, csv_path)
    print(f"CSV 清单已生成: {csv_path}")

    # Step 8: 生成申诉材料
    if args.verbose:
        print("生成申诉材料...")
    from src.engine.appeal_generator import write_appeal_letter
    txt_path = output_dir / "appeal_letter.txt"
    write_appeal_letter(diff_report, hospital_name, txt_path)
    print(f"申诉材料已生成: {txt_path}")

    print(f"\n=== 一键执行完成 ===")
    print(f"输出目录: {output_dir}")
    print(f"生成文件:")
    print(f"  - diff_report.json (中间结果)")
    print(f"  - html_report.html (网页报表)")
    print(f"  - diff_list.csv (CSV清单)")
    print(f"  - appeal_letter.txt (申诉材料草稿)")


def _serialize_diff_report(diff_report: DiffReport) -> dict:
    """将 DiffReport 序列化为字典"""
    return {
        "summary": {
            "total": diff_report.summary.total,
            "unmappable": diff_report.summary.unmappable,
            "price_limit_diff": diff_report.summary.price_limit_diff,
            "spec_diff": diff_report.summary.spec_diff,
            "qty_diff": diff_report.summary.qty_diff,
            "missing": diff_report.summary.missing,
        },
        "diff_list": [
            {
                "his_record_id": d.his_record_id,
                "insurance_record_id": d.insurance_record_id,
                "diff_type": d.diff_type.value if hasattr(d.diff_type, "value") else str(d.diff_type),
                "his_value": d.his_value,
                "insurance_value": d.insurance_value,
                "suggestion": d.suggestion,
            }
            for d in diff_report.diff_list
        ],
        "generated_at": diff_report.generated_at.isoformat() if hasattr(diff_report.generated_at, "isoformat") else str(diff_report.generated_at),
    }


def _deserialize_diff_report(data: dict) -> DiffReport:
    """从字典反序列化为 DiffReport"""
    from src.models import DiffSummary, DiffResult, DiffType
    from datetime import datetime

    summary = DiffSummary(
        total=data["summary"]["total"],
        unmappable=data["summary"]["unmappable"],
        price_limit_diff=data["summary"]["price_limit_diff"],
        spec_diff=data["summary"]["spec_diff"],
        qty_diff=data["summary"]["qty_diff"],
        missing=data["summary"]["missing"],
    )

    diff_list = []
    for d in data["diff_list"]:
        diff_type_str = d["diff_type"]
        # 查找对应的 DiffType
        diff_type = DiffType.UNMAPPABLE
        for dt in DiffType:
            if dt.value == diff_type_str:
                diff_type = dt
                break

        diff_list.append(DiffResult(
            his_record_id=d["his_record_id"],
            insurance_record_id=d["insurance_record_id"],
            diff_type=diff_type,
            his_value=d["his_value"],
            insurance_value=d["insurance_value"],
            suggestion=d["suggestion"],
        ))

    generated_at = datetime.fromisoformat(data["generated_at"]) if "generated_at" in data else datetime.now()

    return DiffReport(summary=summary, diff_list=diff_list, generated_at=generated_at)


def main():
    """CLI 主入口"""
    parser = argparse.ArgumentParser(
        prog="diff-ledger",
        description="医保结算差异枚举台账：枚举 HIS 结算字段与医保平台回执字段的不可映射差异，生成差异台账与申诉材料草稿",
    )

    # 全局参数
    parser.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="显示详细执行信息"
    )
    parser.add_argument(
        "--output-dir", "-o",
        type=str,
        default=None,
        help="输出目录（默认为当前目录或输入文件所在目录）"
    )

    # 子命令
    subparsers = parser.add_subparsers(dest="command", help="子命令")

    # import-his 子命令
    parser_import_his = subparsers.add_parser(
        "import-his",
        help="导入 HIS 结算数据"
    )
    parser_import_his.add_argument(
        "--input", "-i",
        type=str,
        required=True,
        help="输入文件路径（支持 CSV/JSON/Excel）"
    )
    parser_import_his.add_argument(
        "--format", "-f",
        type=str,
        choices=["csv", "json", "excel", "auto"],
        default="auto",
        help="输入文件格式（auto 为自动检测）"
    )

    # import-insurance 子命令
    parser_import_ins = subparsers.add_parser(
        "import-insurance",
        help="导入医保回执数据"
    )
    parser_import_ins.add_argument(
        "--input", "-i",
        type=str,
        required=True,
        help="输入文件路径（支持 CSV/JSON/Excel）"
    )
    parser_import_ins.add_argument(
        "--format", "-f",
        type=str,
        choices=["csv", "json", "excel", "auto"],
        default="auto",
        help="输入文件格式（auto 为自动检测）"
    )

    # detect 子命令
    parser_detect = subparsers.add_parser(
        "detect",
        help="执行差异检测"
    )
    parser_detect.add_argument(
        "--his",
        type=str,
        required=True,
        help="HIS 数据文件路径"
    )
    parser_detect.add_argument(
        "--insurance",
        type=str,
        required=True,
        help="医保回执数据文件路径"
    )
    parser_detect.add_argument(
        "--mapping",
        type=str,
        required=True,
        help="医保编码对照表文件路径（YAML）"
    )

    # report 子命令
    parser_report = subparsers.add_parser(
        "report",
        help="生成报表"
    )
    parser_report.add_argument(
        "--diff",
        type=str,
        required=True,
        help="差异报告文件路径（JSON）"
    )
    parser_report.add_argument(
        "--format", "-f",
        type=str,
        choices=["html", "csv", "txt", "all"],
        default="all",
        help="报表格式（html/csv/txt/all）"
    )
    parser_report.add_argument(
        "--hospital-name",
        type=str,
        default="某医院",
        help="医院名称（用于申诉材料）"
    )

    # run-all 子命令
    parser_run_all = subparsers.add_parser(
        "run-all",
        help="一键执行：导入-检测-报告全流程"
    )
    parser_run_all.add_argument(
        "--his-data",
        type=str,
        required=True,
        help="HIS 数据文件路径（支持 CSV/JSON/Excel）"
    )
    parser_run_all.add_argument(
        "--insurance-data",
        type=str,
        required=True,
        help="医保回执数据文件路径（支持 CSV/JSON/Excel）"
    )
    parser_run_all.add_argument(
        "--mapping-table",
        type=str,
        default="data/insurance_code_mapping.yaml",
        help="医保编码对照表文件路径（YAML，默认 data/insurance_code_mapping.yaml）"
    )
    parser_run_all.add_argument(
        "--hospital-name",
        type=str,
        default="某医院",
        help="医院名称（用于申诉材料模板填充）"
    )

    args = parser.parse_args()

    if args.command is None:
        parser.print_help()
        sys.exit(0)

    # 根据子命令分发
    if args.command == "import-his":
        cmd_import_his(args)
    elif args.command == "import-insurance":
        cmd_import_insurance(args)
    elif args.command == "detect":
        cmd_detect(args)
    elif args.command == "report":
        cmd_report(args)
    elif args.command == "run-all":
        cmd_run_all(args)
    else:
        parser.print_help()
        sys.exit(1)


if __name__ == "__main__":
    main()