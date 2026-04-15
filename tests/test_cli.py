"""CLI 集成测试：测试 run-all、detect、report、import-his、import-insurance 完整流程"""
import json
import subprocess
import sys
from pathlib import Path

import pytest

# 项目根目录（tests/ 的父级）
PROJECT_ROOT = Path(__file__).parent.parent
DATA_DIR = PROJECT_ROOT / "data"


def cli_run(args: list, cwd=None, check=False, capture=True):
    """执行 CLI 命令的辅助函数

    注意：--output-dir 和 --verbose 是全局参数，必须放在子命令之前。
    """
    full_args = [sys.executable, "-m", "src.main"] + args
    kwargs = {"encoding": "utf-8", "errors": "replace"}
    if capture:
        kwargs["capture_output"] = True
    if cwd is not None:
        kwargs["cwd"] = str(cwd)
    if check:
        kwargs["check"] = True
    return subprocess.run(full_args, **kwargs)


class TestCliRunAll:
    """测试 CLI run-all 子命令"""

    def test_run_all_full_flow(self, tmp_path):
        """测试 run-all 完整流程：导入-检测-报告全流程"""
        his_data = DATA_DIR / "his_sample.csv"
        insurance_data = DATA_DIR / "insurance_sample.csv"
        mapping_data = DATA_DIR / "insurance_code_mapping.yaml"
        output_dir = tmp_path / "output"
        output_dir.mkdir()

        # 全局参数 --output-dir 必须放在子命令 run-all 之前
        result = cli_run(
            [
                "--output-dir", str(output_dir),
                "run-all",
                "--his-data", str(his_data),
                "--insurance-data", str(insurance_data),
                "--mapping-table", str(mapping_data),
                "--hospital-name", "测试医院",
            ],
            cwd=str(PROJECT_ROOT),
        )

        assert result.returncode == 0, f"CLI 执行失败: {result.stderr}"

        # 验证输出文件生成
        assert (output_dir / "diff_report.json").exists(), "diff_report.json 未生成"
        assert (output_dir / "html_report.html").exists(), "html_report.html 未生成"
        assert (output_dir / "diff_list.csv").exists(), "diff_list.csv 未生成"
        assert (output_dir / "appeal_letter.txt").exists(), "appeal_letter.txt 未生成"

    def test_run_all_his_file_not_exists(self, tmp_path):
        """测试 run-all 传入不存在的 HIS 文件"""
        result = cli_run(
            [
                "--output-dir", str(tmp_path),
                "run-all",
                "--his-data", str(DATA_DIR / "not_exist.csv"),
                "--insurance-data", str(DATA_DIR / "insurance_sample.csv"),
                "--mapping-table", str(DATA_DIR / "insurance_code_mapping.yaml"),
            ],
            cwd=str(PROJECT_ROOT),
        )

        assert result.returncode != 0, "HIS 文件不存在时应返回非零退出码"
        assert "不存在" in (result.stderr or "") or "not exist" in (result.stderr or "").lower()

    def test_run_all_insurance_file_not_exists(self, tmp_path):
        """测试 run-all 传入不存在的医保文件"""
        result = cli_run(
            [
                "--output-dir", str(tmp_path),
                "run-all",
                "--his-data", str(DATA_DIR / "his_sample.csv"),
                "--insurance-data", str(DATA_DIR / "not_exist.csv"),
                "--mapping-table", str(DATA_DIR / "insurance_code_mapping.yaml"),
            ],
            cwd=str(PROJECT_ROOT),
        )

        assert result.returncode != 0, "医保文件不存在时应返回非零退出码"
        assert "不存在" in (result.stderr or "") or "not exist" in (result.stderr or "").lower()

    def test_run_all_mapping_file_not_exists(self, tmp_path):
        """测试 run-all 传入不存在的对照表文件"""
        result = cli_run(
            [
                "--output-dir", str(tmp_path),
                "run-all",
                "--his-data", str(DATA_DIR / "his_sample.csv"),
                "--insurance-data", str(DATA_DIR / "insurance_sample.csv"),
                "--mapping-table", str(DATA_DIR / "not_exist.yaml"),
            ],
            cwd=str(PROJECT_ROOT),
        )

        assert result.returncode != 0, "对照表文件不存在时应返回非零退出码"
        assert "不存在" in (result.stderr or "") or "not exist" in (result.stderr or "").lower()

    def test_run_all_verbose_flag(self, tmp_path):
        """测试 run-all --verbose 显示详细信息"""
        output_dir = tmp_path / "output"
        output_dir.mkdir()

        result = cli_run(
            [
                "--verbose", "--output-dir", str(output_dir),
                "run-all",
                "--his-data", str(DATA_DIR / "his_sample.csv"),
                "--insurance-data", str(DATA_DIR / "insurance_sample.csv"),
                "--mapping-table", str(DATA_DIR / "insurance_code_mapping.yaml"),
                "--hospital-name", "测试医院",
            ],
            cwd=str(PROJECT_ROOT),
        )

        assert result.returncode == 0
        assert "步骤 1/3" in result.stdout, "verbose 模式应显示步骤信息"
        assert "差异检测" in result.stdout

    def test_run_all_diff_report_json_valid(self, tmp_path):
        """测试 run-all 生成的 diff_report.json 为合法 JSON"""
        output_dir = tmp_path / "output"
        output_dir.mkdir()

        cli_run(
            [
                "--output-dir", str(output_dir),
                "run-all",
                "--his-data", str(DATA_DIR / "his_sample.csv"),
                "--insurance-data", str(DATA_DIR / "insurance_sample.csv"),
                "--mapping-table", str(DATA_DIR / "insurance_code_mapping.yaml"),
                "--hospital-name", "测试医院",
            ],
            cwd=str(PROJECT_ROOT),
            check=True,
        )

        with open(output_dir / "diff_report.json", encoding="utf-8") as f:
            data = json.load(f)

        assert "summary" in data
        assert "diff_list" in data
        assert "generated_at" in data
        assert "total" in data["summary"]
        assert isinstance(data["diff_list"], list)

    def test_run_all_html_report_contains_diff_table(self, tmp_path):
        """测试 run-all 生成的 HTML 报表包含差异表格"""
        output_dir = tmp_path / "output"
        output_dir.mkdir()

        cli_run(
            [
                "--output-dir", str(output_dir),
                "run-all",
                "--his-data", str(DATA_DIR / "his_sample.csv"),
                "--insurance-data", str(DATA_DIR / "insurance_sample.csv"),
                "--mapping-table", str(DATA_DIR / "insurance_code_mapping.yaml"),
                "--hospital-name", "测试医院",
            ],
            cwd=str(PROJECT_ROOT),
            check=True,
        )

        html_content = (output_dir / "html_report.html").read_text(encoding="utf-8")
        assert "<table" in html_content, "HTML 应包含表格"
        assert "差异" in html_content, "HTML 应包含差异相关文字"

    def test_run_all_csv_export_valid(self, tmp_path):
        """测试 run-all 生成的 CSV 清单为合法 CSV"""
        output_dir = tmp_path / "output"
        output_dir.mkdir()

        cli_run(
            [
                "--output-dir", str(output_dir),
                "run-all",
                "--his-data", str(DATA_DIR / "his_sample.csv"),
                "--insurance-data", str(DATA_DIR / "insurance_sample.csv"),
                "--mapping-table", str(DATA_DIR / "insurance_code_mapping.yaml"),
                "--hospital-name", "测试医院",
            ],
            cwd=str(PROJECT_ROOT),
            check=True,
        )

        csv_content = (output_dir / "diff_list.csv").read_text(encoding="utf-8-sig")
        lines = csv_content.strip().split("\n")
        assert len(lines) >= 1, "CSV 应至少有表头行"
        header = lines[0].lower()
        assert "差异类型" in lines[0] or "diff_type" in header, "CSV 表头应包含差异类型字段"

    def test_run_all_appeal_letter_contains_hospital_name(self, tmp_path):
        """测试 run-all 生成的申诉材料包含指定医院名称"""
        output_dir = tmp_path / "output"
        output_dir.mkdir()
        hospital_name = "北京协和医院"

        cli_run(
            [
                "--output-dir", str(output_dir),
                "run-all",
                "--his-data", str(DATA_DIR / "his_sample.csv"),
                "--insurance-data", str(DATA_DIR / "insurance_sample.csv"),
                "--mapping-table", str(DATA_DIR / "insurance_code_mapping.yaml"),
                "--hospital-name", hospital_name,
            ],
            cwd=str(PROJECT_ROOT),
            check=True,
        )

        letter_content = (output_dir / "appeal_letter.txt").read_text(encoding="utf-8")
        assert hospital_name in letter_content, "申诉材料应包含指定医院名称"


class TestCliDetect:
    """测试 CLI detect 子命令"""

    def test_detect_single_step(self, tmp_path):
        """测试 detect 单步执行"""
        his_data = DATA_DIR / "his_sample.csv"
        insurance_data = DATA_DIR / "insurance_sample.csv"
        mapping_data = DATA_DIR / "insurance_code_mapping.yaml"
        output_dir = tmp_path / "output"
        output_dir.mkdir()

        result = cli_run(
            [
                "--output-dir", str(output_dir),
                "detect",
                "--his", str(his_data),
                "--insurance", str(insurance_data),
                "--mapping", str(mapping_data),
            ],
            cwd=str(PROJECT_ROOT),
        )

        assert result.returncode == 0, f"detect 命令失败: {result.stderr}"
        assert (output_dir / "diff_report.json").exists(), "diff_report.json 未生成"

    def test_detect_his_file_not_exists(self, tmp_path):
        """测试 detect 传入不存在的 HIS 文件"""
        result = cli_run(
            [
                "--output-dir", str(tmp_path),
                "detect",
                "--his", str(DATA_DIR / "not_exist.csv"),
                "--insurance", str(DATA_DIR / "insurance_sample.csv"),
                "--mapping", str(DATA_DIR / "insurance_code_mapping.yaml"),
            ],
            cwd=str(PROJECT_ROOT),
        )

        assert result.returncode != 0
        assert "不存在" in (result.stderr or "")

    def test_detect_verbose(self, tmp_path):
        """测试 detect --verbose"""
        output_dir = tmp_path / "output"
        output_dir.mkdir()

        result = cli_run(
            [
                "--verbose", "--output-dir", str(output_dir),
                "detect",
                "--his", str(DATA_DIR / "his_sample.csv"),
                "--insurance", str(DATA_DIR / "insurance_sample.csv"),
                "--mapping", str(DATA_DIR / "insurance_code_mapping.yaml"),
            ],
            cwd=str(PROJECT_ROOT),
        )

        assert result.returncode == 0
        assert "加载 HIS 数据" in result.stdout


class TestCliReport:
    """测试 CLI report 子命令"""

    def test_report_from_json(self, tmp_path):
        """测试 report 从 diff_report.json 生成报表"""
        # 先运行 detect 生成 diff_report.json
        output_dir = tmp_path / "output"
        output_dir.mkdir()

        cli_run(
            [
                "--output-dir", str(output_dir),
                "detect",
                "--his", str(DATA_DIR / "his_sample.csv"),
                "--insurance", str(DATA_DIR / "insurance_sample.csv"),
                "--mapping", str(DATA_DIR / "insurance_code_mapping.yaml"),
            ],
            cwd=str(PROJECT_ROOT),
            check=True,
        )

        diff_json = output_dir / "diff_report.json"
        report_output = tmp_path / "report_output"
        report_output.mkdir()

        # 运行 report
        result = cli_run(
            [
                "--output-dir", str(report_output),
                "report",
                "--diff", str(diff_json),
                "--format", "all",
                "--hospital-name", "测试医院",
            ],
            cwd=str(PROJECT_ROOT),
        )

        assert result.returncode == 0, f"report 命令失败: {result.stderr}"
        assert (report_output / "diff_report.html").exists(), "HTML 报表未生成"
        assert (report_output / "diff_list.csv").exists(), "CSV 清单未生成"
        assert (report_output / "appeal_letter.txt").exists(), "申诉材料未生成"

    def test_report_format_html_only(self, tmp_path):
        """测试 report --format html 仅生成 HTML"""
        # 先运行 detect
        output_dir = tmp_path / "output"
        output_dir.mkdir()

        cli_run(
            [
                "--output-dir", str(output_dir),
                "detect",
                "--his", str(DATA_DIR / "his_sample.csv"),
                "--insurance", str(DATA_DIR / "insurance_sample.csv"),
                "--mapping", str(DATA_DIR / "insurance_code_mapping.yaml"),
            ],
            cwd=str(PROJECT_ROOT),
            check=True,
        )

        diff_json = output_dir / "diff_report.json"
        report_output = tmp_path / "report_output"
        report_output.mkdir()

        result = cli_run(
            [
                "--output-dir", str(report_output),
                "report",
                "--diff", str(diff_json),
                "--format", "html",
            ],
            cwd=str(PROJECT_ROOT),
        )

        assert result.returncode == 0
        assert (report_output / "diff_report.html").exists()
        # CSV 和 TXT 不应生成（因为只有 --format html）
        assert not (report_output / "diff_list.csv").exists()

    def test_report_diff_file_not_exists(self, tmp_path):
        """测试 report 传入不存在的 diff 文件"""
        result = cli_run(
            [
                "--output-dir", str(tmp_path),
                "report",
                "--diff", str(DATA_DIR / "not_exist.json"),
            ],
            cwd=str(PROJECT_ROOT),
        )

        assert result.returncode != 0
        assert "不存在" in (result.stderr or "")


class TestCliImport:
    """测试 CLI import-his 和 import-insurance 子命令"""

    def test_import_his_csv(self, tmp_path):
        """测试 import-his 导入 CSV"""
        csv_content = """id,patient_id,date,item_code,item_name,category,quantity,unit_price,total_price
1,P001,2026-04-01,YPG001,阿莫西林胶囊,药品,2,12.50,25.00
2,P001,2026-04-01,ZL001,普通门诊诊查费,诊疗项,1,10.00,10.00"""
        test_file = tmp_path / "test_his.csv"
        test_file.write_text(csv_content, encoding="utf-8")
        output_dir = tmp_path / "output"
        output_dir.mkdir()

        result = cli_run(
            [
                "--output-dir", str(output_dir),
                "import-his",
                "--input", str(test_file),
            ],
            cwd=str(PROJECT_ROOT),
        )

        assert result.returncode == 0, f"import-his 失败: {result.stderr}"
        assert (output_dir / "his_parsed.json").exists(), "his_parsed.json 未生成"

    def test_import_insurance_csv(self, tmp_path):
        """测试 import-insurance 导入 CSV"""
        csv_content = """id,patient_id,date,item_code,item_name,category,quantity,unit_price,reimburse_amount,pay_status
1,P001,2026-04-01,YPG001,阿莫西林胶囊,药品,2,12.50,25.00,可给付"""
        test_file = tmp_path / "test_insurance.csv"
        test_file.write_text(csv_content, encoding="utf-8")
        output_dir = tmp_path / "output"
        output_dir.mkdir()

        result = cli_run(
            [
                "--output-dir", str(output_dir),
                "import-insurance",
                "--input", str(test_file),
            ],
            cwd=str(PROJECT_ROOT),
        )

        assert result.returncode == 0, f"import-insurance 失败: {result.stderr}"
        assert (output_dir / "insurance_parsed.json").exists(), "insurance_parsed.json 未生成"

    def test_import_his_file_not_exists(self, tmp_path):
        """测试 import-his 传入不存在的文件"""
        result = cli_run(
            [
                "--output-dir", str(tmp_path),
                "import-his",
                "--input", str(DATA_DIR / "not_exist.csv"),
            ],
            cwd=str(PROJECT_ROOT),
        )

        assert result.returncode != 0
        assert "不存在" in (result.stderr or "")


class TestCliHelp:
    """测试 CLI 帮助信息"""

    def test_main_help(self):
        """测试主命令帮助"""
        result = cli_run(["--help"], cwd=str(PROJECT_ROOT))
        assert result.returncode == 0
        assert "import-his" in result.stdout
        assert "import-insurance" in result.stdout
        assert "detect" in result.stdout
        assert "report" in result.stdout
        assert "run-all" in result.stdout

    def test_subcommand_help(self):
        """测试子命令帮助"""
        result = cli_run(["run-all", "--help"], cwd=str(PROJECT_ROOT))
        assert result.returncode == 0
        assert "--his-data" in result.stdout
        assert "--insurance-data" in result.stdout
        assert "--mapping-table" in result.stdout
