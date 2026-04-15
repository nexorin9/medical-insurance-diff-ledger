"""解析器工厂：根据文件扩展名自动分发到对应解析器"""
from pathlib import Path
from typing import Literal

from src.models import HisRecord, InsuranceRecord

from src.parsers.csv_parser import HisCsvParser, InsuranceCsvParser
from src.parsers.json_parser import HisJsonParser, InsuranceJsonParser
from src.parsers.excel_parser import HisExcelParser, InsuranceExcelParser


# 支持的文件格式
SupportedFormat = Literal["csv", "json", "excel"]


class ParserFactory:
    """解析器工厂类"""

    # 格式到扩展名的映射
    FORMAT_EXTENSIONS: dict[SupportedFormat, tuple[str, ...]] = {
        "csv": (".csv",),
        "json": (".json",),
        "excel": (".xlsx", ".xls"),
    }

    @classmethod
    def get_format(cls, file_path: str | Path) -> SupportedFormat:
        """
        根据文件路径获取格式类型

        Args:
            file_path: 文件路径

        Returns:
            文件格式 (csv/json/excel)

        Raises:
            ValueError: 不支持的格式
        """
        ext = Path(file_path).suffix.lower()
        for fmt, extensions in cls.FORMAT_EXTENSIONS.items():
            if ext in extensions:
                return fmt
        raise ValueError(f"不支持的文件格式: {ext}，支持的格式: csv, json, excel")

    @classmethod
    def get_parser(cls, file_path: str | Path, record_type: Literal["his", "insurance"]) -> tuple:
        """
        根据文件路径和记录类型获取对应解析器

        Args:
            file_path: 文件路径
            record_type: 记录类型 ("his" 或 "insurance")

        Returns:
            (解析器实例, 记录类型泛型)

        Raises:
            ValueError: 不支持的格式或记录类型
        """
        fmt = cls.get_format(file_path)

        if record_type == "his":
            if fmt == "csv":
                return HisCsvParser(), HisRecord
            elif fmt == "json":
                return HisJsonParser(), HisRecord
            elif fmt == "excel":
                return HisExcelParser(), HisRecord
        elif record_type == "insurance":
            if fmt == "csv":
                return InsuranceCsvParser(), InsuranceRecord
            elif fmt == "json":
                return InsuranceJsonParser(), InsuranceRecord
            elif fmt == "excel":
                return InsuranceExcelParser(), InsuranceRecord

        raise ValueError(f"不支持的记录类型: {record_type}")


def unified_parse(
    file_path: str | Path,
    record_type: Literal["his", "insurance"]
) -> list[HisRecord] | list[InsuranceRecord]:
    """
    统一解析入口函数

    根据文件扩展名自动选择合适的解析器，将数据解析为 HisRecord 或 InsuranceRecord 列表。

    Args:
        file_path: 数据文件路径 (支持 CSV/JSON/Excel)
        record_type: 记录类型
            - "his": HIS 结算数据
            - "insurance": 医保回执数据

    Returns:
        解析后的记录列表

    Raises:
        ValueError: 不支持的文件格式

    Example:
        >>> his_records = unified_parse("data/his_sample.csv", "his")
        >>> insurance_records = unified_parse("data/insurance_sample.json", "insurance")
    """
    parser, _ = ParserFactory.get_parser(file_path, record_type)
    return parser.parse(file_path)


def HisParser(file_path: str | Path | None = None) -> HisCsvParser | HisJsonParser | HisExcelParser:
    """
    HIS 数据解析器工厂函数

    根据文件扩展名返回对应的 HIS 解析器。
    如果不提供 file_path，返回可以手动调用 parse() 的解析器实例。

    Args:
        file_path: 可选，文件路径。如果提供则直接返回配置好的解析器。

    Returns:
        对应格式的 HIS 解析器实例

    Example:
        >>> parser = HisParser("data/his.csv")
        >>> records = parser.parse("data/his.csv")

        # 或者直接使用 unified_parse
        >>> records = unified_parse("data/his.csv", "his")
    """
    if file_path is None:
        # 返回默认解析器（CSV）
        return HisCsvParser()

    fmt = ParserFactory.get_format(file_path)
    if fmt == "csv":
        return HisCsvParser()
    elif fmt == "json":
        return HisJsonParser()
    elif fmt == "excel":
        return HisExcelParser()

    raise ValueError(f"不支持的格式: {fmt}")


def InsuranceParser(file_path: str | Path | None = None) -> InsuranceCsvParser | InsuranceJsonParser | InsuranceExcelParser:
    """
    医保回执数据解析器工厂函数

    根据文件扩展名返回对应的医保解析器。
    如果不提供 file_path，返回可以手动调用 parse() 的解析器实例。

    Args:
        file_path: 可选，文件路径。如果提供则直接返回配置好的解析器。

    Returns:
        对应格式的医保解析器实例

    Example:
        >>> parser = InsuranceParser("data/insurance.csv")
        >>> records = parser.parse("data/insurance.csv")

        # 或者直接使用 unified_parse
        >>> records = unified_parse("data/insurance.csv", "insurance")
    """
    if file_path is None:
        # 返回默认解析器（CSV）
        return InsuranceCsvParser()

    fmt = ParserFactory.get_format(file_path)
    if fmt == "csv":
        return InsuranceCsvParser()
    elif fmt == "json":
        return InsuranceJsonParser()
    elif fmt == "excel":
        return InsuranceExcelParser()

    raise ValueError(f"不支持的格式: {fmt}")