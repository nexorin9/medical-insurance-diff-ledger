"""单元测试 - 映射表：医保编码对照表加载和查询"""
import pytest
from pathlib import Path

from src.mapping_table import MappingTable, load_mapping_table


# 使用 data/ 目录下的真实示例数据
YAML_PATH = Path(__file__).parent.parent / "data" / "insurance_code_mapping.yaml"


class TestMappingTable:
    """医保编码对照表测试"""

    @pytest.fixture
    def table(self):
        """加载对照表 fixture"""
        return MappingTable(str(YAML_PATH))

    # ---- 精确查询：find_by_insurance_code ----

    def test_find_by_insurance_code_exact_match(self, table):
        """测试按医保编码精确查询 - 药品"""
        result = table.find_by_insurance_code("B000001")
        assert result is not None
        assert result["hospital_code"] == "YPG001"
        assert result["insurance_name"] == "阿莫西林胶囊"
        assert result["category"] == "药品"
        assert result["pay_status"] == "可给付"

    def test_find_by_insurance_code_material(self, table):
        """测试按医保编码精确查询 - 材料（限价）"""
        result = table.find_by_insurance_code("D002002")
        assert result is not None
        assert result["hospital_code"] == "CL004"
        assert result["insurance_name"] == "创可贴"
        assert result["category"] == "材料"
        assert result["pay_status"] == "限价"
        assert "限价5元" in result["remark"]

    def test_find_by_insurance_code_not_found(self, table):
        """测试按医保编码查询 - 不存在的编码返回 None"""
        result = table.find_by_insurance_code("NOTEXIST999")
        assert result is None

    def test_find_by_insurance_code_empty_string(self, table):
        """测试按医保编码查询 - 空字符串返回 None"""
        result = table.find_by_insurance_code("")
        assert result is None

    # ---- 反向查询：find_by_hospital_code ----

    def test_find_by_hospital_code_exact_match(self, table):
        """测试按医院编码反向查询 - 诊疗项"""
        result = table.find_by_hospital_code("ZL001")
        assert result is not None
        assert result["insurance_code"] == "C001001"
        assert result["insurance_name"] == "普通门诊诊查费"
        assert result["category"] == "诊疗项"
        assert result["pay_status"] == "可给付"

    def test_find_by_hospital_code_material(self, table):
        """测试按医院编码反向查询 - 材料（可给付）"""
        result = table.find_by_hospital_code("CL001")
        assert result is not None
        assert result["insurance_code"] == "D001001"
        assert result["insurance_name"] == "一次性注射器 5ml"
        assert result["category"] == "材料"
        assert result["pay_status"] == "可给付"

    def test_find_by_hospital_code_not_found(self, table):
        """测试按医院编码查询 - 不存在的编码返回 None"""
        result = table.find_by_hospital_code("NOTEXIST888")
        assert result is None

    def test_find_by_hospital_code_empty_string(self, table):
        """测试按医院编码查询 - 空字符串返回 None"""
        result = table.find_by_hospital_code("")
        assert result is None

    # ---- 双向索引一致性 ----

    def test_bidirectional_consistency(self, table):
        """测试双向索引一致性：从医院编码查到，再从医保编码查回，结果一致"""
        # 从医院编码出发
        by_hosp = table.find_by_hospital_code("YPG002")
        assert by_hosp is not None
        ins_code = by_hosp["insurance_code"]

        # 从医保编码折返
        by_ins = table.find_by_insurance_code(ins_code)
        assert by_ins is not None
        assert by_ins["hospital_code"] == "YPG002"
        assert by_ins["insurance_name"] == by_hosp["insurance_name"]

    # ---- 未找到时的返回值 ----

    def test_none_when_not_found_by_insurance_code(self, table):
        """测试 find_by_insurance_code 未找到时返回 None（不抛异常）"""
        result = table.find_by_insurance_code("UNKNOWN")
        assert result is None
        assert isinstance(result, type(None))

    def test_none_when_not_found_by_hospital_code(self, table):
        """测试 find_by_hospital_code 未找到时返回 None（不抛异常）"""
        result = table.find_by_hospital_code("UNKNOWN")
        assert result is None
        assert isinstance(result, type(None))

    # ---- 辅助方法测试 ----

    def test_get_all_returns_list(self, table):
        """测试 get_all 返回所有条目"""
        all_items = table.get_all()
        assert isinstance(all_items, list)
        assert len(all_items) == 22  # 示例数据共 22 条（药品7 + 诊疗项7 + 材料8）

    def test_get_by_category_filter(self, table):
        """测试按类别筛选"""
        drugs = table.get_by_category("药品")
        assert len(drugs) == 7  # 7 条药品记录

        materials = table.get_by_category("材料")
        assert len(materials) == 8  # 8 条材料记录

        procedures = table.get_by_category("诊疗项")
        assert len(procedures) == 7  # 7 条诊疗项记录

    def test_get_pay_status_found(self, table):
        """测试快速获取给付状态 - 存在的情况"""
        status = table.get_pay_status("YPG001")
        assert status == "可给付"

        status_limited = table.get_pay_status("CL004")
        assert status_limited == "限价"

    def test_get_pay_status_not_found(self, table):
        """测试快速获取给付状态 - 不存在时返回 None"""
        status = table.get_pay_status("NOTEXIST")
        assert status is None


class TestLoadMappingTable:
    """load_mapping_table 便捷函数测试"""

    def test_load_mapping_table_returns_table(self):
        """测试便捷函数返回 MappingTable 实例"""
        table = load_mapping_table(str(YAML_PATH))
        assert isinstance(table, MappingTable)
        assert table.find_by_insurance_code("B000001") is not None

    def test_load_nonexistent_file_raises(self):
        """测试加载不存在的文件抛出 FileNotFoundError"""
        with pytest.raises(FileNotFoundError):
            load_mapping_table("/nonexistent/path/mapping.yaml")
