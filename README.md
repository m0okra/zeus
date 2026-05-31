# Zeus - 同步辐射数据处理工具

## 概述

Zeus 是一个基于 Python 与 Demeter 的 X 射线吸收光谱（XAS）数据处理工具，对数据文件的处理方式与**Demeter::Data Perl API**（[Demeter](https://bruceravel.github.io/demeter/) v0.9.27 / Athena）完全一致。

项目使用 Demeter 作为唯一的计算后端，能够读取原始 mu(E) 数据，通过单次 Perl 进程调用 Demeter 框架批量处理所有数据集，并生成与 Athena 兼容的输出文件（.chik、.nor、.prj 等）。

Demeter 后端直接调用 Demeter::Data Perl API 执行完整的预处理管线，与 Athena **完全相同** 的代码路径，精度与 Athena（无调参）输出完全一致。

## 项目结构

```
zeus/
├── zeus.py                     # 入口脚本
├── config.json                 # 处理参数配置
├── README.md                   # 本文件
├── dataraw/                    # 输入数据目录
│   ├── D-Fe-NiFe_LDH.txt
│   ├── D-NiFe-LDH-Ni.txt
│   ├── ...
├── output/                     # 输出目录
│   ├── athena.prj              # Athena 项目文件（gzip 压缩）
│   ├── *.chik                  # 各数据集的 k-space 文件
│   ├── marked.nor              # 归一化 mu(E)（多列）
│   ├── marked.chik2            # k²χ(k)（多列）
│   ├── marked.chik3            # k³χ(k)（多列）
│   ├── marked.chir_mag         # |χ(R)| 傅里叶变换幅值（多列）
│   └── summary.txt             # 处理摘要
└── zeus/                       # 模块包
    ├── __init__.py
    ├── main.py                 # 入口和 CLI
    ├── config.py               # 配置加载和元素识别
    ├── constants.py            # 物理常量
    ├── element.py              # 元素与吸收边识别
    ├── io.py                   # 文件读写
    ├── data.py                 # XAFSData 数据类
    ├── demeter_backend.py      # Demeter::Data Perl API 后端（批量处理）
    ├── prj_reader.py           # Athena 项目文件 (.prj) 读取器
    ├── window.py               # 窗函数（输出使用）
    └── project.py              # 项目输出写入
```

## 安装

```bash
# 必需依赖
pip install -r requirements.txt
```

### Demeter 后端环境配置

需要安装 [Demeter for Windows](https://bruceravel.github.io/demeter/)。安装后在 `config.json` 中配置：

```json
"perl_path": "D:\\Program Files (x86)\\DemeterPerl\\perl\\bin\\perl.exe"
```

系统会自动检测 `c/bin` 目录中的 Ifeffit.dll 和 Fortran 运行时。

## 使用方法

```bash
python zeus.py                    # 默认处理 dataraw/ 下的所有文件
python zeus.py -o output_dir      # 指定输出目录
python zeus.py -c config.json     # 指定配置文件
python zeus.py -p project.prj     # 从 Athena 项目文件读取数据（代替 dataraw/）
```

### 计算后端

Zeus 使用 **Demeter** 后端，直接调用 Demeter::Data Perl API 执行完整的预处理管线。这是与 Athena **完全相同** 的代码路径。

**批量模式**：单次 Perl 进程加载 Demeter 框架后处理所有数据集。

| 步骤 | API 调用 | 底层实现 |
|------|----------|---------|
| 归一化 | `$data->normalize` | Ifeffit `pre_edge()` Fortran 核心 |
| 背景扣除 | `$data->autobk` | Ifeffit `spline()` Fortran 核心 |
| 傅里叶变换 | `$data->fft` | Ifeffit `fftf()` Fortran 核心 |

**精度**：与 Athena（无调参）输出完全一致——marked.nor 差异 < 0.0004%，chi 中位数差异 0.0000%。

## 处理流程

1. **数据读取**：从 `dataraw/` 目录读取 energy 和 xmu 两列数据，或通过 `-p` 选项从 Athena 项目文件 (.prj) 读取
2. **元素识别**：文件名匹配 → Elam 边能量数据库最近邻搜索（`find_edge`，与 Demeter/Athena 同算法）
3. **E0 确定**：Ifeffit 导数最大值法（匹配 Athena 默认行为）
4. **归一化**：由 Demeter::Data 的 `normalize` 方法执行
5. **背景扣除**：由 Demeter::Data 的 `autobk` 方法执行
6. **傅里叶变换**：由 Demeter::Data 的 `fft` 方法执行
7. **输出生成**：
   - `athena.prj`：Perl Data::Dumper 格式项目文件（gzip）
   - `*.chik`：各数据集的 k 空间输出（7 列：k, χ, kχ, k²χ, k³χ, window, energy）
   - `marked.nor`/`chik2`/`chik3`/`chir_mag`：多列汇总文件
   - `summary.txt`：处理参数摘要

## 配置参数

参见 `config.json`，主要包括：

| 参数 | 说明 | 默认值 |
|------|------|--------|
| backend | 计算后端 | demeter |
| perl_path | Perl 解释器路径 | (空) |
| bkg.pre1/pre2 | 前边拟合范围 (eV) | -150/-30 |
| bkg.nor1/nor2 | 后边拟合范围 (eV) | 150/-100 |
| bkg.nnorm | 后边多项式阶数 | 3 |
| bkg.rbkg | R 空间背景扣除半径 (Å) | 1.0 |
| bkg.kw | k 权重 | 2 |
| bkg.kwindow | k 空间窗函数 | hanning |
| fft.kmin/kmax | FT k 范围 (Å⁻¹) | 3/0（0=用 spl2-2 自动确定） |
| fft.dk | 窗函数展宽 (Å⁻¹) | 1.0 |
| bft.rmin/rmax | 反傅里叶变换 R 范围 (Å) | 1/3 |

## 精度验证

经 `output_ref` 参考目录验证，当参数一致时输出与 Athena 完美对齐：

| 文件 | vs output_ref |
|------|---------------|
| marked.nor | **< 0.0004%** |
| Individual .chik (chi) | **0.0000%** med |
| Individual .chik (chik2) | **0.0000%** med |
| marked.chik2 | **0.0000%** med |
| marked.chir_mag | **0.0000%** med |

## 许可

本仓库代码使用MIT许可证发布。Demeter/Ifeffit是Bruce Ravel的专有软件，受其各自的许可条款约束。
