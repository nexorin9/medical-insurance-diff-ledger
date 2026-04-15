# 医保结算差异枚举台账

枚举 HIS 结算字段与医保平台回执字段的不可映射差异，生成差异台账与申诉材料草稿。

## 项目简介

本工具用于帮助医院医保办、信息科快速识别和梳理 HIS 结算数据与医保平台回执之间的差异，减少人工对账工作量，支持差异台账导出和申诉材料生成。

## 核心功能

- **多格式数据导入**：支持 CSV、JSON、Excel 格式的 HIS 结算数据和医保回执数据
- **智能字段映射**：自动识别不同医院的列名差异（如「项目编码」/「商品编码」/「item_code」等别名）
- **差异检测引擎**：自动识别不可映射、限价差、规格差、数量差、缺失记录等差异类型
- **医保编码对照表**：内置 YAML 格式的医保编码对照表，支持双索引查询
- **多格式报表导出**：支持 HTML 差异台账报表、CSV 清单、申诉材料文本生成
- **CLI 工具**：提供完整的命令行界面，支持一键执行全流程

## 技术栈

- Python 3.9+
- pandas（数据处理）
- openpyxl（Excel 支持）
- pyyaml（YAML 配置）
- Pydantic（数据模型）

## 安装

```bash
pip install -r requirements.txt
```

## 快速开始

### 准备数据

将 HIS 结算数据和医保回执数据放入 `data/` 目录，或使用内置示例数据（`data/his_sample.csv` 和 `data/insurance_sample.csv`）。

### 一键运行

```bash
python -m src.main run-all --his-data data/his_sample.csv --insurance-data data/insurance_sample.csv --hospital-name XX医院
```

### 分步执行

1. 导入 HIS 数据：
```bash
python -m src.main import-his --input data/his_sample.csv --format csv
```

2. 导入医保数据：
```bash
python -m src.main import-insurance --input data/insurance_sample.csv --format csv
```

3. 执行差异检测：
```bash
python -m src.main detect --his data/his_sample.csv --insurance data/insurance_sample.csv --mapping data/insurance_code_mapping.yaml
```

4. 生成报表：
```bash
python -m src.main report --diff diff_report.json --output ./output --format all
```

## CLI 子命令详解

### 全局参数

| 参数 | 说明 |
|------|------|
| `-v, --verbose` | 显示详细执行信息 |
| `-o, --output-dir DIR` | 输出目录（默认为当前目录或输入文件所在目录） |

### import-his - 导入 HIS 数据

```bash
python -m src.main import-his --input FILE [--format csv|json|excel|auto]
```

- `--input, -i`：输入文件路径（支持 CSV/JSON/Excel）
- `--format, -f`：输入文件格式（auto 为自动检测扩展名）

### import-insurance - 导入医保数据

```bash
python -m src.main import-insurance --input FILE [--format csv|json|excel|auto]
```

- `--input, -i`：输入文件路径（支持 CSV/JSON/Excel）
- `--format, -f`：输入文件格式（auto 为自动检测扩展名）

### detect - 执行差异检测

```bash
python -m src.main detect --his FILE --insurance FILE --mapping FILE
```

- `--his`：HIS 数据文件路径
- `--insurance`：医保回执数据文件路径
- `--mapping`：医保编码对照表文件路径（YAML格式）

### report - 生成报表

```bash
python -m src.main report --diff FILE [--format html|csv|txt|all] [--hospital-name NAME]
```

- `--diff`：差异报告文件路径（JSON，由 detect 命令生成）
- `--format, -f`：报表格式（html/csv/txt/all，all 为生成全部格式）
- `--hospital-name`：医院名称（用于申诉材料模板填充）

### run-all - 一键执行全流程

```bash
python -m src.main run-all --his-data FILE --insurance-data FILE [--mapping-table FILE] [--hospital-name NAME]
```

- `--his-data`：HIS 数据文件路径（支持 CSV/JSON/Excel）
- `--insurance-data`：医保回执数据文件路径（支持 CSV/JSON/Excel）
- `--mapping-table`：医保编码对照表文件路径（默认为 `data/insurance_code_mapping.yaml`）
- `--hospital-name`：医院名称（用于申诉材料模板填充，默认为"某医院"）

## 输出文件说明

一键执行和 report 命令会在指定输出目录生成以下文件：

| 文件名 | 格式 | 说明 |
|--------|------|------|
| `diff_report.json` | JSON | 差异检测中间结果（供后续报表生成使用） |
| `html_report.html` | HTML | 网页版差异台账报表，支持打印 |
| `diff_list.csv` | CSV | 差异清单，编码 UTF-8-sig（可直接用 Excel 打开） |
| `appeal_letter.txt` | TXT | 申诉材料草稿（含医院名称、差异明细、签字栏） |

### HTML 报表内容

- 表头：项目名称、生成时间
- 摘要区：各类型差异计数统计
- 明细表：序号、差异类型、HIS项目名称、医保项目名称、HIS值、医保值、差异量、建议
- 支持浏览器打印功能

## 项目结构

```
medical-insurance-diff-ledger/
├── README.md
├── requirements.txt
├── pyproject.toml
├── .gitignore
├── buymeacoffee.png
├── src/
│   ├── main.py           # CLI 主入口
│   ├── models.py          # 数据模型
│   ├── config.py          # 配置管理
│   ├── mapping_table.py   # 医保编码对照表
│   ├── engine/
│   │   ├── mapper.py      # 映射逻辑
│   │   ├── detector.py    # 差异检测
│   │   └── appeal_generator.py  # 申诉材料生成
│   ├── parsers/
│   │   ├── csv_parser.py
│   │   ├── json_parser.py
│   │   ├── excel_parser.py
│   │   └── factory.py
│   └── reports/
│       ├── html_reporter.py
│       └── csv_exporter.py
├── data/
│   ├── insurance_code_mapping.yaml  # 医保编码对照表
│   ├── his_sample.csv               # 示例 HIS 数据
│   └── insurance_sample.csv         # 示例医保回执
└── templates/
```

## 差异类型说明

| 差异类型 | 说明 |
|---------|------|
| 不可映射 | HIS 项目在医保对照表中无对应记录 |
| 限价差 | 医保限价与 HIS 定价不一致 |
| 规格差 | 同一项目规格描述不一致（如 10ml vs 10mL） |
| 数量差 | 同一项目数量不一致 |
| 缺失 | HIS 或医保记录中某方缺失 |

## 使用场景

- 医院医保办月度对账
- 医保信息系统切换时的数据校验
- 等级评审材料准备
- 飞行检查自查

## 注意事项

- 本工具生成的申诉材料为初稿，需人工审核确认
- 差异检测结果仅供参考，不作为最终裁定依据
- 使用前请备份原始数据

---

## 支持作者

如果您觉得这个项目对您有帮助，欢迎打赏支持！
Wechat:gdgdmp
![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| 币种 | 地址 |
|------|------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |
