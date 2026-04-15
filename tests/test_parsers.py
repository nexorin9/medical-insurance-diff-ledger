"""单元测试 - 解析器：CSV/JSON/Excel 解析器"""
import json
import tempfile
from datetime import date
from pathlib import Path

import pytest

from src.models import HisRecord, InsuranceRecord, PayStatus
from src.parsers.csv_parser import HisCsvParser, InsuranceCsvParser, _detect_encoding, _strip_bom
from src.parsers.json_parser import HisJsonParser, InsuranceJsonParser
from src.parsers.excel_parser import HisExcelParser, InsuranceExcelParser
from src.parsers.factory import ParserFactory, unified_parse, HisParser, InsuranceParser


class TestCsvParser:
    """CSV 解析器测试"""

    def test_his_csv_basic_parsing(self, tmp_path):
        """测试 HIS CSV 基本解析"""
        csv_content = """id,patient_id,date,item_code,item_name,category,quantity,unit_price,total_price
1,P001,2026-04-01,YPG001,阿莫西林胶囊,药品,2,12.50,25.00
2,P001,2026-04-01,ZL001,普通门诊诊查费,诊疗项,1,10.00,10.00"""
        file_path = tmp_path / "his_test.csv"
        file_path.write_text(csv_content, encoding="utf-8")

        parser = HisCsvParser()
        records = parser.parse(file_path)

        assert len(records) == 2
        assert records[0].id == "1"
        assert records[0].patient_id == "P001"
        assert records[0].item_code == "YPG001"
        assert records[0].item_name == "阿莫西林胶囊"
        assert records[0].category == "药品"
        assert records[0].quantity == 2.0
        assert records[0].unit_price == 12.50
        assert records[0].total_price == 25.00
        assert records[1].drg_code is None

    def test_his_csv_field_alias_mapping(self, tmp_path):
        """测试 HIS CSV 字段别名映射"""
        csv_content = """记录id,患者id,结算日期,商品编码,商品名称,项目类别,数量,单价,总金额
1,P001,2026-04-01,YPG001,阿莫西林胶囊,药品,2,12.50,25.00"""
        file_path = tmp_path / "his_alias.csv"
        file_path.write_text(csv_content, encoding="utf-8")

        parser = HisCsvParser()
        records = parser.parse(file_path)

        assert len(records) == 1
        assert records[0].id == "1"
        assert records[0].patient_id == "P001"

    def test_his_csv_chinese_header_alias(self, tmp_path):
        """测试 HIS CSV 中文列名别名"""
        csv_content = """单据号,社保卡号,就诊日期,项目编码,项目名称,分类,数量,单价格,费用
1,P001,2026-04-01,YPG001,阿莫西林胶囊,药品,2,12.50,25.00"""
        file_path = tmp_path / "his_chinese.csv"
        file_path.write_text(csv_content, encoding="utf-8")

        parser = HisCsvParser()
        records = parser.parse(file_path)

        assert len(records) == 1
        assert records[0].id == "1"
        assert records[0].patient_id == "P001"

    def test_insurance_csv_basic_parsing(self, tmp_path):
        """测试医保 CSV 基本解析"""
        csv_content = """id,patient_id,date,item_code,item_name,category,quantity,unit_price,reimburse_amount,pay_status,insurance_code
1,P001,2026-04-01,YPG001,阿莫西林胶囊,药品,2,12.50,25.00,可给付,B000001
2,P002,2026-04-01,CL001,一次性注射器,材料,1,3.00,3.00,不可给付,D001001"""
        file_path = tmp_path / "insurance_test.csv"
        file_path.write_text(csv_content, encoding="utf-8")

        parser = InsuranceCsvParser()
        records = parser.parse(file_path)

        assert len(records) == 2
        assert records[0].id == "1"
        assert records[0].patient_id == "P001"
        assert records[0].reimburse_amount == 25.00
        assert records[0].pay_status == PayStatus.PAYABLE
        assert records[0].insurance_code == "B000001"
        assert records[1].pay_status == PayStatus.NOT_PAYABLE

    def test_insurance_csv_pay_status_fuzzy_match(self, tmp_path):
        """测试医保给付状态模糊匹配"""
        csv_content = """id,patient_id,date,item_code,item_name,category,quantity,unit_price,reimburse_amount,pay_status
1,P001,2026-04-01,YPG001,测试药,药品,1,10.00,10.00,可给付
2,P002,2026-04-01,YPG002,测试药2,药品,1,20.00,0,不可给付
3,P003,2026-04-01,YPG003,测试药3,药品,1,30.00,25.00,限价"""
        file_path = tmp_path / "insurance_status.csv"
        file_path.write_text(csv_content, encoding="utf-8")

        parser = InsuranceCsvParser()
        records = parser.parse(file_path)

        assert records[0].pay_status == PayStatus.PAYABLE
        assert records[1].pay_status == PayStatus.NOT_PAYABLE
        assert records[2].pay_status == PayStatus.PRICE_LIMITED

    def test_csv_utf8_bom(self, tmp_path):
        """测试 UTF-8 BOM 处理"""
        csv_content = """id,patient_id,date,item_code,item_name,category,quantity,unit_price,total_price
1,P001,2026-04-01,YPG001,阿莫西林胶囊,药品,2,12.50,25.00"""
        file_path = tmp_path / "his_bom.csv"
        file_path.write_bytes(b"\xef\xbb\xbf" + csv_content.encode("utf-8"))

        parser = HisCsvParser()
        records = parser.parse(file_path)

        assert len(records) == 1
        assert records[0].item_name == "阿莫西林胶囊"

    def test_csv_gbk_encoding(self, tmp_path):
        """测试 GBK 编码处理"""
        csv_content = """id,patient_id,date,item_code,item_name,category,quantity,unit_price,total_price
1,P001,2026-04-01,YPG001,阿莫西林胶囊,药品,2,12.50,25.00"""
        file_path = tmp_path / "his_gbk.csv"
        file_path.write_text(csv_content, encoding="gbk")

        parser = HisCsvParser()
        records = parser.parse(file_path)

        assert len(records) == 1
        assert records[0].item_name == "阿莫西林胶囊"

    def test_csv_empty_lines_skipped(self, tmp_path):
        """测试空行跳过"""
        csv_content = """id,patient_id,date,item_code,item_name,category,quantity,unit_price,total_price
1,P001,2026-04-01,YPG001,阿莫西林胶囊,药品,2,12.50,25.00

2,P002,2026-04-01,YPG002,布洛芬,药品,1,15.00,15.00

"""
        file_path = tmp_path / "his_empty.csv"
        file_path.write_text(csv_content, encoding="utf-8")

        parser = HisCsvParser()
        records = parser.parse(file_path)

        assert len(records) == 2

    def test_detect_encoding(self, tmp_path):
        """测试编码检测"""
        # UTF-8 文件
        utf8_file = tmp_path / "utf8.txt"
        utf8_file.write_text("测试", encoding="utf-8")
        assert _detect_encoding(utf8_file) == "utf-8"

        # GBK 文件
        gbk_file = tmp_path / "gbk.txt"
        gbk_file.write_text("测试", encoding="gbk")
        assert _detect_encoding(gbk_file) == "gbk"

    def test_strip_bom(self):
        """测试 BOM 移除"""
        assert _strip_bom("\ufeffhello") == "hello"
        assert _strip_bom("hello") == "hello"


class TestJsonParser:
    """JSON 解析器测试"""

    def test_his_json_list_format(self, tmp_path):
        """测试 HIS JSON 列表格式解析"""
        json_content = [
            {
                "id": "1",
                "patient_id": "P001",
                "date": "2026-04-01",
                "item_code": "YPG001",
                "item_name": "阿莫西林胶囊",
                "category": "药品",
                "quantity": 2,
                "unit_price": 12.50,
                "total_price": 25.00
            },
            {
                "id": "2",
                "patient_id": "P001",
                "date": "2026-04-01",
                "item_code": "ZL001",
                "item_name": "普通门诊诊查费",
                "category": "诊疗项",
                "quantity": 1,
                "unit_price": 10.00,
                "total_price": 10.00
            }
        ]
        file_path = tmp_path / "his_test.json"
        file_path.write_text(json.dumps(json_content, ensure_ascii=False), encoding="utf-8")

        parser = HisJsonParser()
        records = parser.parse(file_path)

        assert len(records) == 2
        assert records[0].id == "1"
        assert records[0].item_name == "阿莫西林胶囊"
        assert records[1].item_name == "普通门诊诊查费"

    def test_his_json_wrapped_format(self, tmp_path):
        """测试 HIS JSON 包装格式解析（{records: [...]}）"""
        json_content = {
            "records": [
                {
                    "id": "1",
                    "patient_id": "P001",
                    "date": "2026-04-01",
                    "item_code": "YPG001",
                    "item_name": "阿莫西林胶囊",
                    "category": "药品",
                    "quantity": 2,
                    "unit_price": 12.50,
                    "total_price": 25.00
                }
            ]
        }
        file_path = tmp_path / "his_wrapped.json"
        file_path.write_text(json.dumps(json_content, ensure_ascii=False), encoding="utf-8")

        parser = HisJsonParser()
        records = parser.parse(file_path)

        assert len(records) == 1
        assert records[0].id == "1"

    def test_insurance_json_parsing(self, tmp_path):
        """测试医保 JSON 解析"""
        json_content = [
            {
                "id": "1",
                "patient_id": "P001",
                "date": "2026-04-01",
                "item_code": "YPG001",
                "item_name": "阿莫西林胶囊",
                "category": "药品",
                "quantity": 2,
                "unit_price": 12.50,
                "reimburse_amount": 25.00,
                "pay_status": "可给付",
                "insurance_code": "B000001"
            }
        ]
        file_path = tmp_path / "insurance_test.json"
        file_path.write_text(json.dumps(json_content, ensure_ascii=False), encoding="utf-8")

        parser = InsuranceJsonParser()
        records = parser.parse(file_path)

        assert len(records) == 1
        assert records[0].pay_status == PayStatus.PAYABLE
        assert records[0].insurance_code == "B000001"

    def test_insurance_json_pay_status_fuzzy(self, tmp_path):
        """测试医保 JSON 给付状态模糊匹配"""
        json_content = [
            {"id": "1", "pay_status": "可给付"},
            {"id": "2", "pay_status": "不可给付"},
            {"id": "3", "pay_status": "限价"}
        ]
        file_path = tmp_path / "insurance_status.json"
        file_path.write_text(json.dumps(json_content), encoding="utf-8")

        parser = InsuranceJsonParser()
        records = parser.parse(file_path)

        assert records[0].pay_status == PayStatus.PAYABLE
        assert records[1].pay_status == PayStatus.NOT_PAYABLE
        assert records[2].pay_status == PayStatus.PRICE_LIMITED

    def test_insurance_json_chinese_keys(self, tmp_path):
        """测试医保 JSON 中文键名"""
        # 使用别名中已有的键名，而非"记录id"（不在别名列表中会生成默认id）
        json_content = [
            {
                "id": "1",
                "patient_id": "P001",
                "日期": "2026-04-01",
                "项目编码": "YPG001",
                "项目名称": "阿莫西林胶囊",
                "类别": "药品",
                "数量": 2,
                "单价": 12.50,
                "报销金额": 25.00,
                "给付状态": "可给付"
            }
        ]
        file_path = tmp_path / "insurance_chinese.json"
        file_path.write_text(json.dumps(json_content, ensure_ascii=False), encoding="utf-8")

        parser = InsuranceJsonParser()
        records = parser.parse(file_path)

        assert len(records) == 1
        assert records[0].id == "1"
        assert records[0].patient_id == "P001"
        assert records[0].item_name == "阿莫西林胶囊"

    def test_json_utf8_sig_encoding(self, tmp_path):
        """测试 UTF-8-SIG 编码 JSON"""
        json_content = [{"id": "1", "item_name": "阿莫西林胶囊"}]
        file_path = tmp_path / "his_sig.json"
        file_path.write_bytes(b"\xef\xbb\xbf" + json.dumps(json_content, ensure_ascii=False).encode("utf-8"))

        parser = HisJsonParser()
        records = parser.parse(file_path)

        assert len(records) == 1


class TestExcelParser:
    """Excel 解析器测试"""

    def test_his_excel_parsing(self, tmp_path):
        """测试 HIS Excel 解析"""
        import openpyxl

        wb = openpyxl.Workbook()
        ws = wb.active
        ws.append(["id", "patient_id", "date", "item_code", "item_name", "category", "quantity", "unit_price", "total_price"])
        ws.append(["1", "P001", "2026-04-01", "YPG001", "阿莫西林胶囊", "药品", "2", "12.50", "25.00"])
        ws.append(["2", "P001", "2026-04-01", "ZL001", "普通门诊诊查费", "诊疗项", "1", "10.00", "10.00"])

        file_path = tmp_path / "his_test.xlsx"
        wb.save(file_path)
        wb.close()

        parser = HisExcelParser()
        records = parser.parse(file_path)

        assert len(records) == 2
        assert records[0].id == "1"
        assert records[0].item_name == "阿莫西林胶囊"
        assert records[1].item_name == "普通门诊诊查费"

    def test_insurance_excel_parsing(self, tmp_path):
        """测试医保 Excel 解析"""
        import openpyxl

        wb = openpyxl.Workbook()
        ws = wb.active
        ws.append(["id", "patient_id", "date", "item_code", "item_name", "category", "quantity", "unit_price", "reimburse_amount", "pay_status"])
        ws.append(["1", "P001", "2026-04-01", "YPG001", "阿莫西林胶囊", "药品", "2", "12.50", "25.00", "可给付"])

        file_path = tmp_path / "insurance_test.xlsx"
        wb.save(file_path)
        wb.close()

        parser = InsuranceExcelParser()
        records = parser.parse(file_path)

        assert len(records) == 1
        assert records[0].pay_status == PayStatus.PAYABLE

    def test_excel_empty_rows_skipped(self, tmp_path):
        """测试 Excel 空行跳过"""
        import openpyxl

        wb = openpyxl.Workbook()
        ws = wb.active
        ws.append(["id", "patient_id", "date", "item_code", "item_name", "category", "quantity", "unit_price", "total_price"])
        ws.append(["1", "P001", "2026-04-01", "YPG001", "阿莫西林胶囊", "药品", "2", "12.50", "25.00"])
        ws.append([None, None, None, None, None, None, None, None, None])  # 空行
        ws.append(["2", "P002", "2026-04-01", "ZL001", "诊查费", "诊疗项", "1", "10.00", "10.00"])

        file_path = tmp_path / "his_empty.xlsx"
        wb.save(file_path)
        wb.close()

        parser = HisExcelParser()
        records = parser.parse(file_path)

        assert len(records) == 2


class TestParserFactory:
    """解析器工厂测试"""

    def test_get_format_csv(self, tmp_path):
        """测试 CSV 格式识别"""
        assert ParserFactory.get_format(tmp_path / "test.csv") == "csv"

    def test_get_format_json(self, tmp_path):
        """测试 JSON 格式识别"""
        assert ParserFactory.get_format(tmp_path / "test.json") == "json"

    def test_get_format_xlsx(self, tmp_path):
        """测试 XLSX 格式识别"""
        assert ParserFactory.get_format(tmp_path / "test.xlsx") == "excel"

    def test_get_format_xls(self, tmp_path):
        """测试 XLS 格式识别"""
        assert ParserFactory.get_format(tmp_path / "test.xls") == "excel"

    def test_get_format_unsupported(self, tmp_path):
        """测试不支持的格式"""
        with pytest.raises(ValueError, match="不支持的文件格式"):
            ParserFactory.get_format(tmp_path / "test.xml")

    def test_get_parser_his_csv(self, tmp_path):
        """测试获取 HIS CSV 解析器"""
        parser, record_cls = ParserFactory.get_parser(tmp_path / "his.csv", "his")
        assert isinstance(parser, HisCsvParser)
        assert record_cls == HisRecord

    def test_get_parser_his_json(self, tmp_path):
        """测试获取 HIS JSON 解析器"""
        parser, record_cls = ParserFactory.get_parser(tmp_path / "his.json", "his")
        assert isinstance(parser, HisJsonParser)
        assert record_cls == HisRecord

    def test_get_parser_insurance_csv(self, tmp_path):
        """测试获取医保 CSV 解析器"""
        parser, record_cls = ParserFactory.get_parser(tmp_path / "ins.csv", "insurance")
        assert isinstance(parser, InsuranceCsvParser)
        assert record_cls == InsuranceRecord

    def test_unified_parse_csv(self, tmp_path):
        """测试统一解析入口 - CSV"""
        csv_content = """id,patient_id,date,item_code,item_name,category,quantity,unit_price,total_price
1,P001,2026-04-01,YPG001,阿莫西林胶囊,药品,2,12.50,25.00"""
        file_path = tmp_path / "his.csv"
        file_path.write_text(csv_content, encoding="utf-8")

        records = unified_parse(file_path, "his")
        assert len(records) == 1
        assert records[0].id == "1"

    def test_HisParser_default(self):
        """测试 HisParser 工厂函数（无参数）"""
        parser = HisParser()
        assert isinstance(parser, HisCsvParser)

    def test_InsuranceParser_default(self):
        """测试 InsuranceParser 工厂函数（无参数）"""
        parser = InsuranceParser()
        assert isinstance(parser, InsuranceCsvParser)


class TestParserEdgeCases:
    """解析器边界情况测试"""

    def test_empty_csv(self, tmp_path):
        """测试空 CSV 文件"""
        file_path = tmp_path / "empty.csv"
        file_path.write_text("", encoding="utf-8")

        parser = HisCsvParser()
        records = parser.parse(file_path)
        assert len(records) == 0

    def test_csv_only_header(self, tmp_path):
        """测试仅有表头的 CSV"""
        file_path = tmp_path / "header_only.csv"
        file_path.write_text("id,patient_id,date,item_code,item_name", encoding="utf-8")

        parser = HisCsvParser()
        records = parser.parse(file_path)
        assert len(records) == 0

    def test_invalid_date_format(self, tmp_path):
        """测试无效日期格式（应回退到今天）"""
        csv_content = """id,patient_id,date,item_code,item_name,category,quantity,unit_price,total_price
1,P001,invalid-date,YPG001,阿莫西林胶囊,药品,2,12.50,25.00"""
        file_path = tmp_path / "his_invalid_date.csv"
        file_path.write_text(csv_content, encoding="utf-8")

        parser = HisCsvParser()
        records = parser.parse(file_path)
        assert len(records) == 1
        assert records[0].date == date.today()

    def test_missing_optional_fields(self, tmp_path):
        """测试缺失可选字段"""
        csv_content = """id,patient_id,date,item_code,item_name,category,quantity,unit_price,total_price
1,P001,2026-04-01,YPG001,阿莫西林胶囊,药品,2,12.50,25.00"""
        file_path = tmp_path / "his_optional.csv"
        file_path.write_text(csv_content, encoding="utf-8")

        parser = HisCsvParser()
        records = parser.parse(file_path)

        assert len(records) == 1
        assert records[0].drg_code is None
