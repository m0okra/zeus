import argparse

from zeus.config import CFG, get_elem_cfg, guess_element, load_config
from zeus.data import XAFSData
from zeus.demeter_backend import get_demeter_config, normalize_batch
from zeus.io import DATA_DIR, read_data_file
from zeus.prj_reader import read_athena_prj
from zeus.project import OUT_DIR, ZeusProject


def _datasets_from_prj(prj_path, cfg):
    records = read_athena_prj(prj_path)
    datasets = []
    used_names = set()
    for rec in records:
        name = rec["name"] if rec["name"] else rec["group"]
        if not name:
            continue
        base = name
        n = 1
        while name in used_names:
            name = f"{base}_{n}"
            n += 1
        used_names.add(name)
        energy = rec["energy"]
        xmu = rec["xmu"]
        # 元素识别：优先按文件名匹配，
        # 文件名无法识别时退化为按能量最近邻（find_edge）判断。
        # 注意：不能用数据首点能量覆盖文件名识别结果——首点通常位于
        # 吸收边前数百 eV，find_edge 最近邻会误判（如 Co K 边被当成 Pm L1）。
        elem_cfg = guess_element(name, energy=energy)
        if elem_cfg is None:
            elem_cfg = get_elem_cfg(energy)
        bkg_cfg = cfg.get("bkg", {}).copy()
        fft_cfg = cfg.get("fft", {}).copy()
        bft_cfg = cfg.get("bft", {}).copy()
        datasets.append({
            "name": name, "energy": energy, "xmu": xmu,
            "elem_cfg": elem_cfg, "bkg_cfg": bkg_cfg,
            "fft_cfg": fft_cfg, "bft_cfg": bft_cfg, "config": cfg,
        })
    return datasets


def _datasets_from_dataraw(cfg):
    files = sorted(DATA_DIR.glob("*"))
    data_files = []
    for f in files:
        if f.is_file() and not f.name.startswith("."):
            data_files.append(f)
    datasets = []
    for f in data_files:
        name = f.stem
        energy, xmu = read_data_file(f)
        # 元素识别：优先按文件名匹配（与 Athena 一致），
        # 文件名无法识别时退化为按能量最近邻（find_edge）判断。
        # 注意：不能用数据首点能量覆盖文件名识别结果——首点通常位于
        # 吸收边前数百 eV，find_edge 最近邻会误判（如 Co K 边被当成 Pm L1）。
        elem_cfg = guess_element(name, energy=energy)
        if elem_cfg is None:
            elem_cfg = get_elem_cfg(energy)
        bkg_cfg = cfg.get("bkg", {}).copy()
        fft_cfg = cfg.get("fft", {}).copy()
        bft_cfg = cfg.get("bft", {}).copy()
        datasets.append({
            "name": name, "energy": energy, "xmu": xmu,
            "elem_cfg": elem_cfg, "bkg_cfg": bkg_cfg,
            "fft_cfg": fft_cfg, "bft_cfg": bft_cfg, "config": cfg,
        })
    return datasets


def main():
    parser = argparse.ArgumentParser(description="Zeus - 同步辐射数据处理工具")
    parser.add_argument("-o", "--output", type=str, default=None,
                        help="输出目录 (默认: ./output)")
    parser.add_argument("-c", "--config", type=str, default=None,
                        help="配置文件路径 (默认: ./config.json)")
    parser.add_argument("-p", "--prj", type=str, default=None,
                        help="从 Athena 项目文件 (.prj) 读取数据 (代替 dataraw/)")
    args = parser.parse_args()

    if args.config:
        cfg = load_config(args.config)
    else:
        cfg = CFG

    output_dir = args.output or OUT_DIR

    print("=" * 60)
    print("Zeus - Synchrotron Radiation Data Processing")
    print("=" * 60)

    perl_path, env_or_err = get_demeter_config(cfg)
    if not perl_path:
        print(f"  [ERROR] Demeter backend unavailable: {env_or_err}")
        print("  Please ensure Demeter for Windows is installed and perl_path is configured in config.json")
        return
    print(f"  [Backend] Demeter (via {perl_path})")
    print(f"\nOutput directory: {output_dir}")
    print()

    if args.prj:
        print(f"Input source: Athena Project ({args.prj})")
        print()
        datasets = _datasets_from_prj(args.prj, cfg)
    else:
        print(f"Input directory: {DATA_DIR}")
        print()
        datasets = _datasets_from_dataraw(cfg)

    if not datasets:
        print("No data found!")
        return

    project = ZeusProject(output_dir=output_dir)
    print(f"Found {len(datasets)} data records\n")
    batch_results = normalize_batch(datasets)

    for ds in datasets:
        name = ds["name"]
        result = batch_results.get(name, {})
        if not result:
            print(f"  {name}: [WARNING] No results from Demeter")
            continue
        print(f"  {name}:")
        print(f"  -> E0 = {result.get('e0', 0):.3f} eV, step = {result.get('edge_step', 0):.6f}")
        data = XAFSData(name, ds["energy"], ds["xmu"], ds["elem_cfg"],
                       ds["bkg_cfg"], ds["fft_cfg"], ds["bft_cfg"])
        data.load_result(result)
        project.add_data(data)
    print()

    print("Generating output files...")
    project.write_all()

    print("\n" + "=" * 60)
    print("Processing complete!")
    print(f"Output directory: {output_dir}")
    print("=" * 60)


if __name__ == "__main__":
    main()
