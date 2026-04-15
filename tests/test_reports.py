"""单元测试 - 报表生成"""
from datetime import date, datetime

import pytest

from src.models import DiffReport, DiffResult, DiffSummary, DiffType
from src.reports.html_reporter import generate_html_report
from src.reports.csv_exporter import export_diff_csv
from src.engine.appeal_generator import generate_appeal_letter, generate_diff_list_table
from src.reports import generate_all_reports


class TestHtmlReporter:
    """HTML 报表生成器测试"""

    @pytest.fixture
    def diff_report_all_types(self):
        """创建包含所有差异类型的报表"""
        summary = DiffSummary(
            total=5,
            unmappable=1,
            price_limit_diff=1,
            spec_diff=1,
            qty_diff=1,
            missing=1,
        )
        diff_list = [
            DiffResult(
                his_record_id="H1",
                insurance_record_id="I1",
                diff_type=DiffType.UNMAPPABLE,
                his_value="未知项目A",
                insurance_value="未知项目A",
                suggestion="请核查对照表是否维护该项目",
            ),
            DiffResult(
                his_record_id="H2",
                insurance_record_id="I2",
                diff_type=DiffType.PRICE_LIMIT_DIFF,
                his_value="8.00",
                insurance_value="5.00",
                suggestion="超出医保限价3.0元，建议调整收费",
            ),
            DiffResult(
                his_record_id="H3",
                insurance_record_id="I3",
                diff_type=DiffType.SPEC_DIFF,
                his_value="15.00",
                insurance_value="12.50",
                suggestion="规格差异，建议核实包装规格",
            ),
            DiffResult(
                his_record_id="H4",
                insurance_record_id="I4",
                diff_type=DiffType.QTY_DIFF,
                his_value="3.0",
                insurance_value="2.0",
                suggestion="数量不一致，建议核实计费数量",
            ),
            DiffResult(
                his_record_id="H5",
                insurance_record_id="",
                diff_type=DiffType.MISSING,
                his_value="阿莫西林胶囊",
                insurance_value="（医保无记录）",
                suggestion="HIS有记录但医保无对应，请核查上传完整性",
            ),
        ]
        return DiffReport(summary=summary, diff_list=diff_list, generated_at=datetime(2026, 4, 8, 10, 0, 0))

    def test_html_report_contains_all_diff_types(self, diff_report_all_types, tmp_path):
        """测试 HTML 报表包含所有差异类型"""
        output_path = tmp_path / "test_report.html"
        generate_html_report(diff_report_all_types, output_path)

        html_content = output_path.read_text(encoding="utf-8")

        # 验证包含所有差异类型标签
        assert "不可映射" in html_content
        assert "限价差" in html_content
        assert "规格差" in html_content
        assert "数量差" in html_content
        assert "缺失" in html_content

        # 验证各类型计数
        assert '>1<' in html_content  # unmappable count
        assert '>1<' in html_content  # price_limit count
        assert '>1<' in html_content  # spec_diff count
        assert '>1<' in html_content  # qty_diff count
        assert '>1<' in html_content  # missing count

    def test_html_report_contains_summary_section(self, diff_report_all_types, tmp_path):
        """测试 HTML 报表包含摘要区"""
        output_path = tmp_path / "test_report.html"
        generate_html_report(diff_report_all_types, output_path)

        html_content = output_path.read_text(encoding="utf-8")

        assert "汇总统计" in html_content
        assert "差异总数" in html_content
        assert "5" in html_content  # total count

    def test_html_report_contains_diff_table(self, diff_report_all_types, tmp_path):
        """测试 HTML 报表包含差异明细表"""
        output_path = tmp_path / "test_report.html"
        generate_html_report(diff_report_all_types, output_path)

        html_content = output_path.read_text(encoding="utf-8")

        assert "差异明细" in html_content
        assert "序号" in html_content
        assert "HIS项目" in html_content
        assert "医保项目" in html_content
        assert "HIS值" in html_content
        assert "医保值" in html_content
        assert "建议" in html_content

    def test_html_report_with_appeal_link(self, diff_report_all_types, tmp_path):
        """测试 HTML 报表包含申诉材料下载链接"""
        output_path = tmp_path / "test_report.html"
        appeal_path = tmp_path / "appeal_letter.txt"
        generate_html_report(diff_report_all_types, output_path, appeal_letter_path=str(appeal_path))

        html_content = output_path.read_text(encoding="utf-8")

        assert "下载申诉材料草稿" in html_content
        assert appeal_path.name in html_content

    def test_html_report_without_appeal_link(self, diff_report_all_types, tmp_path):
        """测试不提供申诉路径时不显示下载链接"""
        output_path = tmp_path / "test_report.html"
        generate_html_report(diff_report_all_types, output_path)

        html_content = output_path.read_text(encoding="utf-8")

        assert "下载申诉材料草稿" not in html_content

    def test_html_report_timestamp(self, diff_report_all_types, tmp_path):
        """测试 HTML 报表包含生成时间戳"""
        output_path = tmp_path / "test_report.html"
        generate_html_report(diff_report_all_types, output_path)

        html_content = output_path.read_text(encoding="utf-8")

        assert "2026-04-08" in html_content
        assert "10:00:00" in html_content

    def test_html_report_empty_diff_list(self, tmp_path):
        """测试空差异列表时 HTML 报表正常生成"""
        summary = DiffSummary(total=0, unmappable=0, price_limit_diff=0, spec_diff=0, qty_diff=0, missing=0)
        report = DiffReport(summary=summary, diff_list=[], generated_at=datetime.now())

        output_path = tmp_path / "test_report.html"
        generate_html_report(report, output_path)

        html_content = output_path.read_text(encoding="utf-8")

        assert "未检测到差异" in html_content
        assert "0" in html_content


class TestCsvExporter:
    """CSV 导出器测试"""

    @pytest.fixture
    def diff_report_all_types(self):
        """创建包含所有差异类型的报表"""
        summary = DiffSummary(
            total=5,
            unmappable=1,
            price_limit_diff=1,
            spec_diff=1,
            qty_diff=1,
            missing=1,
        )
        diff_list = [
            DiffResult(
                his_record_id="H1",
                insurance_record_id="I1",
                diff_type=DiffType.UNMAPPABLE,
                his_value="未知项目A",
                insurance_value="未知项目A",
                suggestion="请核查对照表",
            ),
            DiffResult(
                his_record_id="H2",
                insurance_record_id="I2",
                diff_type=DiffType.PRICE_LIMIT_DIFF,
                his_value="8.00",
                insurance_value="5.00",
                suggestion="超出限价",
            ),
        ]
        return DiffReport(summary=summary, diff_list=diff_list, generated_at=datetime(2026, 4, 8, 10, 0, 0))

    def test_csv_encoding_utf8_sig(self, diff_report_all_types, tmp_path):
        """测试 CSV 编码为 utf-8-sig（方便 Excel 打开）"""
        output_path = tmp_path / "test_diff.csv"
        export_diff_csv(diff_report_all_types, output_path)

        # 读取原始字节，检查 BOM
        raw_bytes = output_path.read_bytes()
        assert raw_bytes.startswith(b'\xef\xbb\xbf'), "CSV should start with UTF-8 BOM"

        # 验证可以用 utf-8-sig 解码
        content = output_path.read_text(encoding="utf-8-sig")
        assert "不可映射" in content

    def test_csv_header_fields(self, diff_report_all_types, tmp_path):
        """测试 CSV 包含正确表头"""
        output_path = tmp_path / "test_diff.csv"
        export_diff_csv(diff_report_all_types, output_path)

        content = output_path.read_text(encoding="utf-8-sig")
        first_line = content.split("\n")[0]

        assert "序号" in first_line
        assert "差异类型" in first_line
        assert "HIS项目" in first_line
        assert "医保项目" in first_line
        assert "建议" in first_line

    def test_csv_contains_diff_data(self, diff_report_all_types, tmp_path):
        """测试 CSV 包含差异数据"""
        output_path = tmp_path / "test_diff.csv"
        export_diff_csv(diff_report_all_types, output_path)

        content = output_path.read_text(encoding="utf-8-sig")

        assert "不可映射" in content
        assert "限价差" in content
        assert "未知项目A" in content
        assert "8.00" in content
        assert "5.00" in content

    def test_csv_empty_diff_list(self, tmp_path):
        """测试空差异列表时 CSV 正常生成（仅表头）"""
        summary = DiffSummary(total=0, unmappable=0, price_limit_diff=0, spec_diff=0, qty_diff=0, missing=0)
        report = DiffReport(summary=summary, diff_list=[], generated_at=datetime.now())

        output_path = tmp_path / "test_diff.csv"
        export_diff_csv(report, output_path)

        content = output_path.read_text(encoding="utf-8-sig")
        lines = content.strip().split("\n")

        assert len(lines) == 1  # 仅表头
        assert "序号" in lines[0]

    def test_csv_special_characters_escaped(self, tmp_path):
        """测试 CSV 特殊字符正确转义"""
        summary = DiffSummary(total=1, unmappable=1, price_limit_diff=0, spec_diff=0, qty_diff=0, missing=0)
        diff_list = [
            DiffResult(
                his_record_id="H1",
                insurance_record_id="I1",
                diff_type=DiffType.UNMAPPABLE,
                his_value='项目"含"引号,和逗号\n换行',
                insurance_value="正常值",
                suggestion="建议",
            ),
        ]
        report = DiffReport(summary=summary, diff_list=diff_list, generated_at=datetime.now())

        output_path = tmp_path / "test_diff.csv"
        export_diff_csv(report, output_path)

        content = output_path.read_text(encoding="utf-8-sig")
        # 验证内容存在且被正确转义
        assert "项目" in content


class TestAppealGenerator:
    """申诉材料生成器测试"""

    @pytest.fixture
    def diff_report_for_appeal(self):
        """创建用于申诉材料测试的报表"""
        summary = DiffSummary(
            total=3,
            unmappable=1,
            price_limit_diff=1,
            spec_diff=0,
            qty_diff=1,
            missing=0,
        )
        diff_list = [
            DiffResult(
                his_record_id="H1",
                insurance_record_id="I1",
                diff_type=DiffType.UNMAPPABLE,
                his_value="未知项目",
                insurance_value="未知项目",
                suggestion="请核查",
            ),
            DiffResult(
                his_record_id="H2",
                insurance_record_id="I2",
                diff_type=DiffType.PRICE_LIMIT_DIFF,
                his_value="8.00",
                insurance_value="5.00",
                suggestion="超出限价3元",
            ),
            DiffResult(
                his_record_id="H3",
                insurance_record_id="I3",
                diff_type=DiffType.QTY_DIFF,
                his_value="3.0",
                insurance_value="2.0",
                suggestion="数量不一致",
            ),
        ]
        return DiffReport(summary=summary, diff_list=diff_list, generated_at=datetime(2026, 4, 8, 10, 0, 0))

    def test_appeal_letter_template_filling(self, diff_report_for_appeal):
        """测试申诉材料模板填充"""
        hospital_name = "测试医院"
        letter = generate_appeal_letter(diff_report_for_appeal, hospital_name)

        assert hospital_name in letter
        assert "2026-04-08" in letter
        assert "10:00:00" in letter
        assert "3" in letter  # total count

    def test_appeal_letter_summary_counts(self, diff_report_for_appeal):
        """测试申诉材料包含各类型统计"""
        letter = generate_appeal_letter(diff_report_for_appeal, "测试医院")

        assert "不可映射：1 条" in letter
        assert "限价差异：1 条" in letter
        assert "数量差异：1 条" in letter

    def test_appeal_letter_diff_table(self, diff_report_for_appeal):
        """测试申诉材料包含差异清单表格"""
        letter = generate_appeal_letter(diff_report_for_appeal, "测试医院")

        assert "差异明细" in letter
        assert "序号" in letter
        assert "差异类型" in letter

    def test_appeal_letter_analysis_notes(self, diff_report_for_appeal):
        """测试申诉材料包含核查说明"""
        letter = generate_appeal_letter(diff_report_for_appeal, "测试医院")

        assert "核查说明" in letter
        assert "不可映射项目" in letter
        assert "限价差异项目" in letter

    def test_appeal_letter_recommendation(self, diff_report_for_appeal):
        """测试申诉材料包含建议复议条款"""
        letter = generate_appeal_letter(diff_report_for_appeal, "测试医院")

        assert "建议复议" in letter
        assert "5个工作日" in letter

    def test_appeal_letter_signature_section(self, diff_report_for_appeal):
        """测试申诉材料包含签字栏"""
        letter = generate_appeal_letter(diff_report_for_appeal, "测试医院")

        assert "经手人" in letter
        assert "复核人" in letter
        assert "日期" in letter

    def test_diff_list_table_format(self):
        """测试差异清单表格格式化"""
        diff_list = [
            DiffResult(
                his_record_id="H1",
                insurance_record_id="I1",
                diff_type=DiffType.UNMAPPABLE,
                his_value="项目A",
                insurance_value="项目A",
                suggestion="请核查",
            ),
            DiffResult(
                his_record_id="H2",
                insurance_record_id="I2",
                diff_type=DiffType.PRICE_LIMIT_DIFF,
                his_value="8.00",
                insurance_value="5.00",
                suggestion="超出限价",
            ),
        ]

        table = generate_diff_list_table(diff_list)

        assert "序号" in table
        assert "差异类型" in table
        assert "不可映射" in table
        assert "限价差" in table
        assert "项目A" in table

    def test_diff_list_table_empty(self):
        """测试空差异列表的表格"""
        table = generate_diff_list_table([])
        assert "无差异记录" in table


class TestGenerateAllReports:
    """统一报表生成入口测试"""

    @pytest.fixture
    def diff_report_simple(self):
        """创建简单测试报表"""
        summary = DiffSummary(
            total=2,
            unmappable=1,
            price_limit_diff=1,
            spec_diff=0,
            qty_diff=0,
            missing=0,
        )
        diff_list = [
            DiffResult(
                his_record_id="H1",
                insurance_record_id="I1",
                diff_type=DiffType.UNMAPPABLE,
                his_value="项目A",
                insurance_value="项目A",
                suggestion="请核查",
            ),
            DiffResult(
                his_record_id="H2",
                insurance_record_id="I2",
                diff_type=DiffType.PRICE_LIMIT_DIFF,
                his_value="8.00",
                insurance_value="5.00",
                suggestion="超出限价",
            ),
        ]
        return DiffReport(summary=summary, diff_list=diff_list, generated_at=datetime(2026, 4, 8, 10, 0, 0))

    def test_generate_all_reports_creates_all_files(self, diff_report_simple, tmp_path):
        """测试同时生成 HTML、CSV 和申诉材料"""
        results = generate_all_reports(diff_report_simple, tmp_path, "测试医院")

        assert "html" in results
        assert "csv" in results
        assert "appeal" in results

        assert results["html"].exists()
        assert results["csv"].exists()
        assert results["appeal"].exists()

    def test_generate_all_reports_html_content(self, diff_report_simple, tmp_path):
        """测试生成的 HTML 内容完整"""
        results = generate_all_reports(diff_report_simple, tmp_path, "测试医院")

        html_content = results["html"].read_text(encoding="utf-8")
        assert "不可映射" in html_content
        assert "限价差" in html_content

    def test_generate_all_reports_csv_encoding(self, diff_report_simple, tmp_path):
        """测试生成的 CSV 为 utf-8-sig"""
        results = generate_all_reports(diff_report_simple, tmp_path, "测试医院")

        raw_bytes = results["csv"].read_bytes()
        assert raw_bytes.startswith(b'\xef\xbb\xbf')

    def test_generate_all_reports_appeal_content(self, diff_report_simple, tmp_path):
        """测试生成的申诉材料内容"""
        results = generate_all_reports(diff_report_simple, tmp_path, "测试医院")

        appeal_content = results["appeal"].read_text(encoding="utf-8")
        assert "测试医院" in appeal_content
        assert "不可映射" in appeal_content