"""单元测试 - 差异检测引擎"""
from datetime import date

import pytest

from src.models import HisRecord, InsuranceRecord, DiffType, DiffReport, PayStatus
from src.engine.detector import DiffDetector, detect_diff
from src.engine.mapper import CodeMapper
from src.mapping_table import MappingTable


class TestDiffDetector:
    """差异检测器测试"""

    @pytest.fixture
    def mapper(self, tmp_path):
        """创建测试用映射表加载器"""
        import yaml
        mapping_data = {
            "mappings": [
                {
                    "hospital_code": "YPG001",
                    "insurance_code": "B000001",
                    "insurance_name": "阿莫西林胶囊",
                    "category": "药品",
                    "pay_status": "可给付"
                },
                {
                    "hospital_code": "YPG002",
                    "insurance_code": "B000002",
                    "insurance_name": "头孢克洛分散片",
                    "category": "药品",
                    "pay_status": "可给付"
                },
                {
                    "hospital_code": "CL004",
                    "insurance_code": "D002002",
                    "insurance_name": "创可贴",
                    "category": "材料",
                    "pay_status": "限价",
                    "limit_price": 5.0
                },
                {
                    "hospital_code": "CL006",
                    "insurance_code": "D003002",
                    "insurance_name": "留置针",
                    "category": "材料",
                    "pay_status": "限价",
                    "limit_price": 30.0
                },
                {
                    "hospital_code": "ZL001",
                    "insurance_code": "C001001",
                    "insurance_name": "普通门诊诊查费",
                    "category": "诊疗项",
                    "pay_status": "可给付"
                }
            ]
        }
        yaml_path = tmp_path / "test_mapping.yaml"
        with open(yaml_path, "w", encoding="utf-8") as f:
            yaml.dump(mapping_data, f, allow_unicode=True)
        return CodeMapper(MappingTable(str(yaml_path)))

    def test_no_diff_identical_records(self, mapper):
        """测试完全匹配的记录无差异"""
        his_records = [
            HisRecord(
                id="1", patient_id="P001", date=date(2026, 4, 1),
                item_code="YPG001", item_name="阿莫西林胶囊", category="药品",
                quantity=2.0, unit_price=12.50, total_price=25.00
            )
        ]
        insurance_records = [
            InsuranceRecord(
                id="I1", patient_id="P001", date=date(2026, 4, 1),
                item_code="YPG001", item_name="阿莫西林胶囊", category="药品",
                quantity=2.0, unit_price=12.50, reimburse_amount=25.00,
                pay_status=PayStatus.PAYABLE, insurance_code="B000001"
            )
        ]

        detector = DiffDetector(mapper)
        report = detector.detect_diff(his_records, insurance_records)

        assert report.summary.total == 0
        assert len(report.diff_list) == 0

    def test_detect_unmappable_no_mapping(self, mapper):
        """测试无法映射：HIS编码在对照表中无对应（需双方记录都存在才能判断UNMAPPABLE）"""
        # UNMAPPABLE需要双方都有记录但HIS编码无法映射到医保编码
        his_records = [
            HisRecord(
                id="1", patient_id="P001", date=date(2026, 4, 1),
                item_code="UNKNOWN", item_name="未知项目", category="药品",
                quantity=1.0, unit_price=10.00, total_price=10.00
            )
        ]
        # 医保有对应记录（patient_id+date+item_code相同），但HIS编码不在对照表
        insurance_records = [
            InsuranceRecord(
                id="I1", patient_id="P001", date=date(2026, 4, 1),
                item_code="UNKNOWN", item_name="未知项目", category="药品",
                quantity=1.0, unit_price=10.00, reimburse_amount=10.00,
                pay_status=PayStatus.PAYABLE, insurance_code=None
            )
        ]

        detector = DiffDetector(mapper)
        report = detector.detect_diff(his_records, insurance_records)

        assert report.summary.total == 1
        assert report.summary.unmappable == 1
        assert report.diff_list[0].diff_type == DiffType.UNMAPPABLE

    def test_detect_price_limit_diff(self, mapper):
        """测试限价差异：HIS单价超出医保限价"""
        his_records = [
            HisRecord(
                id="1", patient_id="P001", date=date(2026, 4, 1),
                item_code="CL004", item_name="创可贴", category="材料",
                quantity=1.0, unit_price=10.00, total_price=10.00  # 限价5元，超出
            )
        ]
        insurance_records = [
            InsuranceRecord(
                id="I1", patient_id="P001", date=date(2026, 4, 1),
                item_code="CL004", item_name="创可贴", category="材料",
                quantity=1.0, unit_price=5.00, reimburse_amount=5.00,
                pay_status=PayStatus.PRICE_LIMITED, insurance_code="D002002"
            )
        ]

        detector = DiffDetector(mapper)
        report = detector.detect_diff(his_records, insurance_records)

        assert report.summary.total == 1
        assert report.summary.price_limit_diff == 1
        assert report.diff_list[0].diff_type == DiffType.PRICE_LIMIT_DIFF
        assert "5.0" in report.diff_list[0].suggestion  # 差额5元

    def test_detect_qty_diff(self, mapper):
        """测试数量差异：HIS数量与医保回执不一致"""
        his_records = [
            HisRecord(
                id="1", patient_id="P001", date=date(2026, 4, 1),
                item_code="YPG001", item_name="阿莫西林胶囊", category="药品",
                quantity=3.0, unit_price=12.50, total_price=37.50  # HIS 3盒
            )
        ]
        insurance_records = [
            InsuranceRecord(
                id="I1", patient_id="P001", date=date(2026, 4, 1),
                item_code="YPG001", item_name="阿莫西林胶囊", category="药品",
                quantity=2.0, unit_price=12.50, reimburse_amount=25.00,  # 医保 2盒
                pay_status=PayStatus.PAYABLE, insurance_code="B000001"
            )
        ]

        detector = DiffDetector(mapper)
        report = detector.detect_diff(his_records, insurance_records)

        assert report.summary.total == 1
        assert report.summary.qty_diff == 1
        assert report.diff_list[0].diff_type == DiffType.QTY_DIFF
        assert "3.0" in report.diff_list[0].suggestion
        assert "2.0" in report.diff_list[0].suggestion

    def test_detect_spec_diff(self, mapper):
        """测试规格差异：单价不同但有医保编码映射"""
        his_records = [
            HisRecord(
                id="1", patient_id="P001", date=date(2026, 4, 1),
                item_code="YPG001", item_name="阿莫西林胶囊", category="药品",
                quantity=1.0, unit_price=15.00, total_price=15.00  # 单价不同
            )
        ]
        insurance_records = [
            InsuranceRecord(
                id="I1", patient_id="P001", date=date(2026, 4, 1),
                item_code="YPG001", item_name="阿莫西林胶囊", category="药品",
                quantity=1.0, unit_price=12.50, reimburse_amount=12.50,
                pay_status=PayStatus.PAYABLE, insurance_code="B000001"
            )
        ]

        detector = DiffDetector(mapper)
        report = detector.detect_diff(his_records, insurance_records)

        assert report.summary.total == 1
        assert report.summary.spec_diff == 1
        assert report.diff_list[0].diff_type == DiffType.SPEC_DIFF

    def test_detect_missing_his_record(self, mapper):
        """测试缺失：HIS无记录但医保有"""
        his_records = []
        insurance_records = [
            InsuranceRecord(
                id="I1", patient_id="P001", date=date(2026, 4, 1),
                item_code="YPG001", item_name="阿莫西林胶囊", category="药品",
                quantity=2.0, unit_price=12.50, reimburse_amount=25.00,
                pay_status=PayStatus.PAYABLE, insurance_code="B000001"
            )
        ]

        detector = DiffDetector(mapper)
        report = detector.detect_diff(his_records, insurance_records)

        assert report.summary.total == 1
        assert report.summary.missing == 1
        assert report.diff_list[0].diff_type == DiffType.MISSING

    def test_detect_missing_insurance_record(self, mapper):
        """测试缺失：HIS有记录但医保无"""
        his_records = [
            HisRecord(
                id="1", patient_id="P001", date=date(2026, 4, 1),
                item_code="YPG001", item_name="阿莫西林胶囊", category="药品",
                quantity=2.0, unit_price=12.50, total_price=25.00
            )
        ]
        insurance_records = []

        detector = DiffDetector(mapper)
        report = detector.detect_diff(his_records, insurance_records)

        assert report.summary.total == 1
        assert report.summary.missing == 1
        assert report.diff_list[0].diff_type == DiffType.MISSING

    def test_record_pairing_by_patient_date_item(self, mapper):
        """测试记录配对逻辑：按 patient_id + date + item_code 配对"""
        his_records = [
            HisRecord(
                id="1", patient_id="P001", date=date(2026, 4, 1),
                item_code="YPG001", item_name="阿莫西林胶囊", category="药品",
                quantity=2.0, unit_price=12.50, total_price=25.00
            ),
            HisRecord(
                id="2", patient_id="P002", date=date(2026, 4, 1),  # 不同患者
                item_code="YPG001", item_name="阿莫西林胶囊", category="药品",
                quantity=1.0, unit_price=12.50, total_price=12.50
            )
        ]
        insurance_records = [
            InsuranceRecord(
                id="I1", patient_id="P001", date=date(2026, 4, 1),
                item_code="YPG001", item_name="阿莫西林胶囊", category="药品",
                quantity=2.0, unit_price=12.50, reimburse_amount=25.00,
                pay_status=PayStatus.PAYABLE, insurance_code="B000001"
            )
            # P002 的医保记录缺失
        ]

        detector = DiffDetector(mapper)
        report = detector.detect_diff(his_records, insurance_records)

        # 应对1条缺失（His有P002，医保无）
        assert report.summary.total == 1
        assert report.summary.missing == 1

    def test_multiple_diff_types(self, mapper):
        """测试多种差异类型共存"""
        his_records = [
            HisRecord(
                id="1", patient_id="P001", date=date(2026, 4, 1),
                item_code="UNKNOWN", item_name="未知项目", category="药品",
                quantity=1.0, unit_price=10.00, total_price=10.00
            ),
            HisRecord(
                id="2", patient_id="P002", date=date(2026, 4, 1),
                item_code="CL004", item_name="创可贴", category="材料",
                quantity=1.0, unit_price=10.00, total_price=10.00
            ),
            HisRecord(
                id="3", patient_id="P003", date=date(2026, 4, 1),
                item_code="YPG001", item_name="阿莫西林胶囊", category="药品",
                quantity=3.0, unit_price=12.50, total_price=37.50
            )
        ]
        # P001在医保也有记录但HIS编码不在对照表->UNMAPPABLE
        # P002限价差->PRICE_LIMIT_DIFF
        # P003数量差->QTY_DIFF
        insurance_records = [
            InsuranceRecord(
                id="I1", patient_id="P001", date=date(2026, 4, 1),
                item_code="UNKNOWN", item_name="未知项目", category="药品",
                quantity=1.0, unit_price=10.00, reimburse_amount=10.00,
                pay_status=PayStatus.PAYABLE, insurance_code=None
            ),
            InsuranceRecord(
                id="I2", patient_id="P002", date=date(2026, 4, 1),
                item_code="CL004", item_name="创可贴", category="材料",
                quantity=1.0, unit_price=5.00, reimburse_amount=5.00,
                pay_status=PayStatus.PRICE_LIMITED, insurance_code="D002002"
            ),
            InsuranceRecord(
                id="I3", patient_id="P003", date=date(2026, 4, 1),
                item_code="YPG001", item_name="阿莫西林胶囊", category="药品",
                quantity=2.0, unit_price=12.50, reimburse_amount=25.00,
                pay_status=PayStatus.PAYABLE, insurance_code="B000001"
            )
        ]

        detector = DiffDetector(mapper)
        report = detector.detect_diff(his_records, insurance_records)

        assert report.summary.total == 3
        assert report.summary.unmappable == 1
        assert report.summary.price_limit_diff == 1
        assert report.summary.qty_diff == 1

    def test_empty_data_both_empty(self, mapper):
        """测试空数据边界情况：双方都为空"""
        detector = DiffDetector(mapper)
        report = detector.detect_diff([], [])

        assert report.summary.total == 0
        assert len(report.diff_list) == 0

    def test_empty_his_records(self, mapper):
        """测试空数据边界情况：仅HIS为空"""
        insurance_records = [
            InsuranceRecord(
                id="I1", patient_id="P001", date=date(2026, 4, 1),
                item_code="YPG001", item_name="阿莫西林胶囊", category="药品",
                quantity=2.0, unit_price=12.50, reimburse_amount=25.00,
                pay_status=PayStatus.PAYABLE, insurance_code="B000001"
            )
        ]

        detector = DiffDetector(mapper)
        report = detector.detect_diff([], insurance_records)

        assert report.summary.total == 1
        assert report.summary.missing == 1

    def test_empty_insurance_records(self, mapper):
        """测试空数据边界情况：仅医保为空"""
        his_records = [
            HisRecord(
                id="1", patient_id="P001", date=date(2026, 4, 1),
                item_code="YPG001", item_name="阿莫西林胶囊", category="药品",
                quantity=2.0, unit_price=12.50, total_price=25.00
            )
        ]

        detector = DiffDetector(mapper)
        report = detector.detect_diff(his_records, [])

        assert report.summary.total == 1
        assert report.summary.missing == 1

    def test_diff_report_summary_statistics(self, mapper):
        """测试 DiffReport.summary 统计正确性"""
        his_records = [
            HisRecord(
                id="1", patient_id="P001", date=date(2026, 4, 1),
                item_code="UNKNOWN", item_name="未知1", category="药品",
                quantity=1.0, unit_price=10.00, total_price=10.00
            ),
            HisRecord(
                id="2", patient_id="P002", date=date(2026, 4, 1),
                item_code="UNKNOWN", item_name="未知2", category="药品",
                quantity=1.0, unit_price=20.00, total_price=20.00
            )
        ]
        insurance_records = []

        detector = DiffDetector(mapper)
        report = detector.detect_diff(his_records, insurance_records)

        assert report.summary.total == 2
        assert report.summary.unmappable == 0  # UNMAPPABLE不计入summary.total
        assert report.summary.missing == 2  # 两条都是缺失

    def test_diff_result_suggestion_content(self, mapper):
        """测试差异建议文本包含关键信息"""
        his_records = [
            HisRecord(
                id="1", patient_id="P001", date=date(2026, 4, 1),
                item_code="UNKNOWN", item_name="未知项目", category="药品",
                quantity=1.0, unit_price=10.00, total_price=10.00
            )
        ]
        insurance_records = []

        detector = DiffDetector(mapper)
        report = detector.detect_diff(his_records, insurance_records)

        diff = report.diff_list[0]
        assert "P001" in diff.suggestion
        assert "2026-04-01" in diff.suggestion
        assert "未知项目" in diff.suggestion
        assert diff.his_value != ""
        assert diff.insurance_value == "（医保无记录）"

    def test_insurance_total_price_vs_reimburse_diff(self, mapper):
        """测试 HIS 总价与医保给付金额差异（归类为限价差）"""
        his_records = [
            HisRecord(
                id="1", patient_id="P001", date=date(2026, 4, 1),
                item_code="YPG001", item_name="阿莫西林胶囊", category="药品",
                quantity=2.0, unit_price=12.50, total_price=30.00  # 总价差异
            )
        ]
        insurance_records = [
            InsuranceRecord(
                id="I1", patient_id="P001", date=date(2026, 4, 1),
                item_code="YPG001", item_name="阿莫西林胶囊", category="药品",
                quantity=2.0, unit_price=12.50, reimburse_amount=25.00,  # 给付25
                pay_status=PayStatus.PAYABLE, insurance_code="B000001"
            )
        ]

        detector = DiffDetector(mapper)
        report = detector.detect_diff(his_records, insurance_records)

        assert report.summary.total == 1
        assert report.summary.price_limit_diff == 1
        assert "5.0" in report.diff_list[0].suggestion  # 差额5元

    def test_detect_diff_convenience_function(self, mapper):
        """测试便捷函数 detect_diff"""
        his_records = [
            HisRecord(
                id="1", patient_id="P001", date=date(2026, 4, 1),
                item_code="UNKNOWN", item_name="未知", category="药品",
                quantity=1.0, unit_price=10.00, total_price=10.00
            )
        ]
        insurance_records = []

        report = detect_diff(his_records, insurance_records, mapper)

        assert report.summary.total == 1
        assert isinstance(report, DiffReport)

    def test_both_records_have_diff_values(self, mapper):
        """测试双方记录都存在差异值的情况"""
        his_records = [
            HisRecord(
                id="1", patient_id="P001", date=date(2026, 4, 1),
                item_code="YPG001", item_name="阿莫西林胶囊", category="药品",
                quantity=2.0, unit_price=12.50, total_price=25.00
            )
        ]
        insurance_records = [
            InsuranceRecord(
                id="I1", patient_id="P001", date=date(2026, 4, 1),
                item_code="YPG001", item_name="阿莫西林胶囊", category="药品",
                quantity=2.0, unit_price=12.50, reimburse_amount=25.00,
                pay_status=PayStatus.PAYABLE, insurance_code="B000001"
            )
        ]

        detector = DiffDetector(mapper)
        report = detector.detect_diff(his_records, insurance_records)

        assert len(report.diff_list) == 0
        assert report.summary.total == 0
        assert report.diff_list == []


class TestDiffDetectorEdgeCases:
    """差异检测器边界情况测试"""

    @pytest.fixture
    def mapper(self, tmp_path):
        """创建测试用映射表加载器"""
        import yaml
        mapping_data = {
            "mappings": [
                {
                    "hospital_code": "YPG001",
                    "insurance_code": "B000001",
                    "insurance_name": "阿莫西林胶囊",
                    "category": "药品",
                    "pay_status": "可给付"
                }
            ]
        }
        yaml_path = tmp_path / "test_mapping.yaml"
        with open(yaml_path, "w", encoding="utf-8") as f:
            yaml.dump(mapping_data, f, allow_unicode=True)
        return CodeMapper(MappingTable(str(yaml_path)))

    def test_same_item_different_patients(self, mapper):
        """测试同一项目不同患者分别处理"""
        his_records = [
            HisRecord(
                id="1", patient_id="P001", date=date(2026, 4, 1),
                item_code="YPG001", item_name="阿莫西林胶囊", category="药品",
                quantity=2.0, unit_price=12.50, total_price=25.00
            ),
            HisRecord(
                id="2", patient_id="P002", date=date(2026, 4, 1),
                item_code="YPG001", item_name="阿莫西林胶囊", category="药品",
                quantity=1.0, unit_price=12.50, total_price=12.50
            )
        ]
        insurance_records = [
            InsuranceRecord(
                id="I1", patient_id="P001", date=date(2026, 4, 1),
                item_code="YPG001", item_name="阿莫西林胶囊", category="药品",
                quantity=2.0, unit_price=12.50, reimburse_amount=25.00,
                pay_status=PayStatus.PAYABLE, insurance_code="B000001"
            )
            # P002 缺失
        ]

        detector = DiffDetector(mapper)
        report = detector.detect_diff(his_records, insurance_records)

        assert report.summary.total == 1
        assert report.summary.missing == 1

    def test_same_item_different_dates(self, mapper):
        """测试同一项目不同日期分别处理"""
        his_records = [
            HisRecord(
                id="1", patient_id="P001", date=date(2026, 4, 1),
                item_code="YPG001", item_name="阿莫西林胶囊", category="药品",
                quantity=2.0, unit_price=12.50, total_price=25.00
            ),
            HisRecord(
                id="2", patient_id="P001", date=date(2026, 4, 2),  # 不同日期
                item_code="YPG001", item_name="阿莫西林胶囊", category="药品",
                quantity=1.0, unit_price=12.50, total_price=12.50
            )
        ]
        insurance_records = [
            InsuranceRecord(
                id="I1", patient_id="P001", date=date(2026, 4, 1),
                item_code="YPG001", item_name="阿莫西林胶囊", category="药品",
                quantity=2.0, unit_price=12.50, reimburse_amount=25.00,
                pay_status=PayStatus.PAYABLE, insurance_code="B000001"
            )
            # 4月2日缺失
        ]

        detector = DiffDetector(mapper)
        report = detector.detect_diff(his_records, insurance_records)

        assert report.summary.total == 1
        assert report.summary.missing == 1

    def test_same_patient_different_items(self, mapper):
        """测试同一患者不同项目分别处理"""
        his_records = [
            HisRecord(
                id="1", patient_id="P001", date=date(2026, 4, 1),
                item_code="YPG001", item_name="阿莫西林胶囊", category="药品",
                quantity=2.0, unit_price=12.50, total_price=25.00
            ),
            HisRecord(
                id="2", patient_id="P001", date=date(2026, 4, 1),
                item_code="UNKNOWN", item_name="未知项目", category="药品",
                quantity=1.0, unit_price=10.00, total_price=10.00
            )
        ]
        insurance_records = [
            InsuranceRecord(
                id="I1", patient_id="P001", date=date(2026, 4, 1),
                item_code="YPG001", item_name="阿莫西林胶囊", category="药品",
                quantity=2.0, unit_price=12.50, reimburse_amount=25.00,
                pay_status=PayStatus.PAYABLE, insurance_code="B000001"
            )
        ]

        detector = DiffDetector(mapper)
        report = detector.detect_diff(his_records, insurance_records)

        assert report.summary.total == 1
        assert report.summary.missing == 1

    def test_generated_at_timestamp(self, mapper):
        """测试 DiffReport 包含生成时间戳"""
        his_records = [
            HisRecord(
                id="1", patient_id="P001", date=date(2026, 4, 1),
                item_code="UNKNOWN", item_name="未知", category="药品",
                quantity=1.0, unit_price=10.00, total_price=10.00
            )
        ]

        detector = DiffDetector(mapper)
        report = detector.detect_diff(his_records, [])

        assert report.generated_at is not None
