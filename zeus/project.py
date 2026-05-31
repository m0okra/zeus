import gzip
import re
from datetime import datetime
from pathlib import Path

import numpy as np

from zeus.constants import ETOK, PI

OUT_DIR = Path(__file__).parent.parent / "output"


class ZeusProject:
    def __init__(self, output_dir=None):
        self.data_list = []
        self.output_dir = Path(output_dir) if output_dir else OUT_DIR
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def add_data(self, data):
        self.data_list.append(data)

    @staticmethod
    def _perl_array(items, indent=0, raw=False):
        pad = " " * indent
        if len(items) == 0:
            return pad + "()"
        parts = []
        for item in items:
            parts.append(ZeusProject._perl_val(item, raw=raw))
        return pad + "(" + ",".join(parts) + ")"

    @staticmethod
    def _perl_val(item, raw=False):
        if raw and isinstance(item, str):
            return item
        if isinstance(item, str):
            stripped = item.strip()
            if stripped == '':
                return "''"
            try:
                int(stripped)
                return stripped
            except ValueError:
                try:
                    float(stripped)
                    return stripped
                except ValueError:
                    pass
            return f"'{item}'"
        if isinstance(item, bool):
            return "1" if item else "0"
        if isinstance(item, (int, np.integer)):
            return str(int(item))
        if isinstance(item, (float, np.floating)):
            val = f"{item:.14g}"
            return val
        if item is None:
            return "undef"
        if isinstance(item, (list, tuple, np.ndarray)):
            sub = []
            for x in item:
                sub.append(ZeusProject._perl_val(x))
            return "[" + ",".join(sub) + "]"
        return str(item)

    def write_chik_files(self):
        for d in self.data_list:
            if d.k is None or len(d.k) == 0:
                continue
            fname = self.output_dir / f"{d.name}.chik"
            dk_step = 0.05
            chik_kmax = getattr(d, 'chik_kmax_val', d.k[-1])
            chik_kmax = max(chik_kmax, 2.0)
            npts = int(round(chik_kmax / dk_step)) + 1
            k_grid = np.arange(npts) * dk_step
            k_grid = k_grid[k_grid <= chik_kmax + 1e-10]

            chi_interp = np.interp(k_grid, d.k, d.chi, left=d.chi[0], right=d.chi[-1])
            win_interp = np.interp(k_grid, d.k, d.win, left=0.0, right=d.win[-1] if d.win is not None else 0.0)

            chik_i = k_grid * chi_interp
            chik2_i = k_grid ** 2 * chi_interp
            chik3_i = k_grid ** 3 * chi_interp
            chiee_interp = d.e0 + k_grid ** 2 / ETOK

            pre_slope = d.pre_slope if d.pre_slope is not None else 0.0
            pre_int = d.pre_intercept if d.pre_intercept is not None else 0.0
            nor1 = d.bkg_cfg.get('nor1', 150)
            nor2 = d.bkg_cfg.get('nor2', -100)
            if nor2 < 0:
                nor2_abs = d.energy[-1] + d.bkg_eshift + nor2
            else:
                nor2_abs = d.e0 + d.bkg_eshift + nor2
            nor1_abs = d.e0 + nor1
            if nor1_abs > nor2_abs:
                nor1_abs, nor2_abs = nor2_abs, nor1_abs

            spl1 = d.bkg_cfg.get('spl1', 0.0)
            spl2_k = d.bkg_spl2_val if d.bkg_spl2_val is not None else (d.k[-1] if d.k is not None and len(d.k) > 0 else 10.0)
            spl1e = d.e0 + d.bkg_eshift
            spl2e = spl1e + spl2_k ** 2 / ETOK

            elem = d.elem_cfg['sym']
            edge = d.elem_cfg['edge']

            fft_kmin_header = getattr(d, 'fft_kmin_val', d.fft_cfg.get('kmin', 3))
            fft_kmax_header = getattr(d, 'fft_kmax_val', fft_kmin_header + 5)

            header_lines = [
                "# XDI/1.0 Athena/0.9.26",
                f"# Element.edge:                  {edge}",
                f"# Element.symbol:                {elem}",
                "# Column.1:                      k inverse Angstrom",
                "# Column.2:                      chi",
                "# Column.3:                      chik",
                "# Column.4:                      chik2",
                "# Column.5:                      chik3",
                "# Column.6:                      window",
                "# Column.7:                      energy",
                f"# Athena.e0:                     {d.e0:.14g}",
                f"# Athena.eshift:                 {d.bkg_eshift:.14g}",
                f"# Athena.rbkg:                   {d.bkg_cfg.get('rbkg', 1.0):.14g}",
                "# Athena.importance:             1",
                "# Athena.standard:               None",
                f"# Athena.bkg_kweight:            {d.bkg_cfg.get('kw', 2)}",
                f"# Athena.edge_step:              {d.edge_step:.7g}",
                "# Athena.fixed_step:             no",
                f"# Athena.pre_edge_range:         {d.bkg_cfg.get('pre1', -150)} {d.bkg_cfg.get('pre2', -30)}",
                f"# Athena.pre_edge_line:          {pre_int:.14g} + {pre_slope:.14g} * E",
                f"# Athena.normalization_range:    {nor1_abs:.14g} {nor2_abs:.14g}",
            ]

            if d.bkg_nc0 is not None:
                header_lines.append(f"# Athena.post_edge_polynomial:   {d.bkg_nc0:.14g} + {d.bkg_nc1:.14g} * E + {d.bkg_nc2:.14g} * E^2")

            header_lines.append(f"# Athena.spline_range_energy:    {spl1e:.14g} {spl2e:.14g}")
            header_lines.append(f"# Athena.clamps:                 {d.bkg_cfg.get('clamp1',0)} {d.bkg_cfg.get('clamp2',24)}")
            header_lines.append(f"# Athena.spline_range_k:         {spl1:.14g} {spl2_k:.14g}")
            header_lines.append(f"# Athena.kweight:                {d.bkg_cfg.get('kw', 2)}")
            header_lines.append(f"# Athena.window:                 {d.bkg_cfg.get('kwindow', 'hanning')}")
            header_lines.append("# Athena.phase_correction:       no")
            header_lines.append(f"# Athena.k_range:                {fft_kmin_header} {fft_kmax_header}")
            header_lines.append(f"# Athena.dk:                     {d.fft_cfg.get('dk', 1)}")
            header_lines.append(f"# Athena.r_range:                {d.bft_cfg.get('rmin', 1)} {d.bft_cfg.get('rmax', 3)}")
            header_lines.append(f"# Athena.dr:                     {d.bft_cfg.get('dr', 0.2)}")
            header_lines.append(f"# Athena.window:                 {d.bft_cfg.get('rwindow', 'hanning')}")
            header_lines.append("# Athena.plot_multiplier:        1")
            header_lines.append("# Athena.y_offset:               0")
            header_lines.append("# ///")
            header_lines.append("#------------------------")
            header_lines.append("#  k chi chik chik2 chik3 win energy")

            cols = np.column_stack([k_grid, chi_interp, chik_i, chik2_i, chik3_i, win_interp, chiee_interp])
            header_str = "\n".join(header_lines) + "\n"
            with open(fname, "w", encoding="ascii") as fh:
                fh.write(header_str)
                np.savetxt(fh, cols, fmt="%14.7e")
            print(f"  [OK] {fname.name}")

    def _write_xdi_many_header(self, fh, filetype_desc, xlabel, xunit, has_energy, valid):
        elem = valid[0].elem_cfg['sym']
        edge = valid[0].elem_cfg['edge']
        names = []
        for d in valid:
            n = d.name.replace(" ", "_")
            names.append(n)
        fh.write("# XDI/1.0 Demeter/0.9.26\n")
        fh.write(f"# Demeter.output_filetype: multicolumn {filetype_desc}\n")
        fh.write(f"# Element.symbol: {elem}\n")
        fh.write(f"# Element.edge: {edge}\n")
        fh.write(f"# Column.1: {xlabel} {xunit}\n")
        col_idx = 2
        if has_energy:
            fh.write("# Column.2: energy eV\n")
            col_idx = 3
        for n in names:
            fh.write(f"# Column.{col_idx}: {n}\n")
            col_idx += 1
        fh.write("#------------------------\n")
        header_parts = [f"#  {xlabel.split()[0] if xlabel else 'x'}"]
        if has_energy:
            header_parts.append("energy")
        header_parts.extend(names)
        fh.write("  ".join(header_parts) + "\n")

    @staticmethod
    def _fmt_val(v):
        if abs(v) < 0.01 and v != 0:
            return f" {v:15.7e}"
        return f" {v:15.7f}"

    @staticmethod
    def _interp_extrap(x, xp, fp):
        """Linear interpolation with linear extrapolation (like np.interp with extrapolation)."""
        if x < xp[0]:
            slope = (fp[1] - fp[0]) / (xp[1] - xp[0])
            return fp[0] + slope * (x - xp[0])
        if x > xp[-1]:
            slope = (fp[-1] - fp[-2]) / (xp[-1] - xp[-2])
            return fp[-1] + slope * (x - xp[-1])
        return float(np.interp(x, xp, fp))

    def write_marked_nor(self):
        fname = self.output_dir / "marked.nor"
        valid = [d for d in self.data_list if d.norm is not None]
        if not valid:
            return
        ref = valid[0]
        e_grid = ref.energy + ref.bkg_eshift
        ncols = 1 + len(valid)
        with open(fname, "w", encoding="ascii") as fh:
            self._write_xdi_many_header(fh, "normalized mu(E)", "energy", "eV", False, valid)
            for i in range(len(e_grid)):
                fh.write(f" {e_grid[i]:15.7f}")
                for d in valid:
                    e_shifted = d.energy + d.bkg_eshift
                    use_flat = d.flat is not None and len(d.flat) == len(d.energy)
                    data_arr = d.flat if use_flat else d.norm
                    v = self._interp_extrap(e_grid[i], e_shifted, data_arr)
                    fh.write(self._fmt_val(v))
                fh.write("\n")
        print(f"  [OK] {fname.name} ({ncols} columns, {len(valid)} datasets)")

    def _write_marked_k(self, fname, filetype_desc, data_attr, kweight):
        valid = [d for d in self.data_list if getattr(d, data_attr, None) is not None]
        if not valid:
            return
        ref = valid[0]
        chik_kmax = getattr(ref, 'chik_kmax_val', ref.k[-1])
        chik_kmax = max(chik_kmax, 2.0)
        dk = 0.05
        npts = int(round(chik_kmax / dk)) + 1
        k_grid = np.arange(npts) * dk
        k_grid = k_grid[k_grid <= chik_kmax + 1e-10]
        ncols = 2 + len(valid)
        with open(fname, "w", encoding="ascii") as fh:
            self._write_xdi_many_header(fh, filetype_desc, "k", "inverse Angstrom", True, valid)
            for i in range(len(k_grid)):
                fh.write(f" {k_grid[i]:15.7e}")
                chiee = ref.e0 + k_grid[i] ** 2 / ETOK
                fh.write(f" {chiee:15.7f}")
                for d in valid:
                    arr = getattr(d, data_attr)
                    chi_interp = np.interp(k_grid[i], d.k, arr, left=0.0, right=arr[-1])
                    v = (k_grid[i] ** kweight) * chi_interp
                    fh.write(self._fmt_val(v))
                fh.write("\n")
        print(f"  [OK] {fname.name} ({ncols} columns, {len(valid)} datasets)")

    def write_marked_chik2(self):
        self._write_marked_k(self.output_dir / "marked.chik2", "k^2 * chi(k)", "chi", 2)

    def write_marked_chik3(self):
        self._write_marked_k(self.output_dir / "marked.chik3", "k^3 * chi(k)", "chi", 3)

    def write_marked_chir_mag(self):
        fname = self.output_dir / "marked.chir_mag"
        valid = [d for d in self.data_list if d.chir_mag is not None]
        if not valid:
            return
        ref = valid[0]
        r_grid = ref.r
        ncols = 1 + len(valid)
        with open(fname, "w", encoding="ascii") as fh:
            self._write_xdi_many_header(fh, "magnitude of chi(R)", "R", "Angstrom", False, valid)
            for i in range(len(r_grid)):
                fh.write(f" {r_grid[i]:15.7e}")
                for d in valid:
                    v = np.interp(r_grid[i], d.r, d.chir_mag, left=0.0, right=0.0)
                    fh.write(self._fmt_val(v))
                fh.write("\n")
        print(f"  [OK] {fname.name} ({ncols} columns, {len(valid)} datasets)")

    def write_athena_prj(self):
        fname = self.output_dir / "athena.prj"
        now_str = datetime.now().strftime("%Y-%m-%dT%H:%M:%S")
        lines = []
        lines.append("# Athena project file -- Demeter version 0.9.26\n")
        lines.append(f"# This file created at {now_str}\n")
        lines.append("# Using Demeter 0.9.26 with perl 5.024000 and using Ifeffit 1.2.12 on Windows 10\n")
        lines.append("\n")

        for d in self.data_list:
            g = re.sub(r'[^a-zA-Z0-9_]', '_', d.name)
            lines.append(f"$old_group = '{g}';\n")

            npts = len(d.energy)
            e0 = d.e0
            edge_step = d.edge_step
            pre_slope = d.pre_slope if d.pre_slope is not None else 0.0
            pre_intercept = d.pre_intercept if d.pre_intercept is not None else 0.0
            elem = d.elem_cfg['sym']
            z = d.z

            bkg_nor2_cfg = d.bkg_cfg.get('nor2', -100.0)
            if bkg_nor2_cfg < 0:
                nor2_val = d.energy[-1] + d.bkg_eshift - e0 + bkg_nor2_cfg
            else:
                nor2_val = bkg_nor2_cfg

            fft_kmin_val = d.fft_cfg.get('kmin', 3.0)
            bft_rmin = d.bft_cfg.get('rmin', 1)
            bft_rmax = d.bft_cfg.get('rmax', 3)
            rbkg = d.bkg_cfg.get('rbkg', 1.0)

            recommended_kmax = max(z * 0.5, 3.0)
            bkg_spl2_k = getattr(d, 'bkg_spl2_val', None)
            if bkg_spl2_k is None:
                bkg_spl2_k = recommended_kmax
            fft_kmax_val = recommended_kmax - 2.0
            maxk_val = recommended_kmax - 0.3

            spl2e_val = bkg_spl2_k ** 2 / ETOK
            nknots_val = max(3, int(2 * (bkg_spl2_k - 0.0) * rbkg / PI))
            nidp_val = round(2 * (fft_kmax_val - fft_kmin_val) * (bft_rmax - bft_rmin) / PI, 14)
            epsk_val = (d.energy[1] - d.energy[0]) * 1.1e-5 if npts > 1 else 1.3e-4
            epsr_val = d.energy[-1] * 3e-7 if npts > 1 else 3e-3

            nc0 = d.bkg_nc0 if d.bkg_nc0 is not None else 0.0
            nc1 = d.bkg_nc1 if d.bkg_nc1 is not None else 0.0
            nc2 = d.bkg_nc2 if d.bkg_nc2 is not None else 0.0

            label_name = d.name
            file_path = f"D:\\\\Files\\\\Python\\\\Zeus\\\\dataraw\\\\{label_name}"

            args_list = [
                ("bkg_spl2", str(bkg_spl2_k)),
                ("file", file_path),
                ("bkg_rbkg", str(d.bkg_cfg.get('rbkg', 1.0))),
                ("bkg_spl1e", '0'),
                ("bkg_clamp1", str(int(d.bkg_cfg.get('clamp1', 0)))),
                ("tying", '0'),
                ("marked", '1'),
                ("display", '0'),
                ("update_columns", '0'),
                ("prjrecord", ''),
                ("rebinned", '0'),
                ("recordtype", "mu(E)"),
                ("update_fft", '1'),
                ("is_xmu", '1'),
                ("npts", str(npts)),
                ("inv", '0'),
                ("multiplier", '1'),
                ("bkg_cl", '0'),
                ("label", label_name),
                ("recommended_kmax", str(recommended_kmax)),
                ("bkg_algorithm", "autobk"),
                ("bkg_e0", str(e0)),
                ("bft_rmax", str(d.bft_cfg.get('rmax', 3))),
                ("signal_scale", '1'),
                ("bkg_nnorm", str(d.bkg_cfg.get('nnorm', 3))),
                ("frozen", '0'),
                ("fft_kmin", str(fft_kmin_val)),
                ("bkg_nor2", str(nor2_val)),
                ("bkg_former_e0", '0'),
                ("generated", '0'),
                ("plot_scale", '1'),
                ("bkg_pre1", str(d.bkg_cfg.get('pre1', -150.0))),
                ("update_norm", '1'),
                ("plot_yoffset", '0'),
                ("xdi_will_be_cloned", '0'),
                ("bkg_delta_eshift", '0'),
                ("quenched", '0'),
                ("beamline_identified", '0'),
                ("columns", "1 2"),
                ("bkg_nor1", str(d.bkg_cfg.get('nor1', 150.0))),
                ("from_athena", '0'),
                ("chi_string", ''),
                ("bkg_pre2", str(d.bkg_cfg.get('pre2', -30.0))),
                ("fft_pcpathgroup", ''),
                ("quickmerge", '0'),
                ("importance", '1'),
                ("plotkey", ''),
                ("denominator", '1'),
                ("bkg_tie_e0", '0'),
                ("is_col", '1'),
                ("fft_kmax", str(fft_kmax_val)),
                ("provenance", f"column data file {file_path}"),
                ("referencegroup", ''),
                ("bkg_nclamp", str(d.bkg_cfg.get('nclamp', 5))),
                ("trouble", ''),
                ("collided", '0'),
                ("source", file_path),
                ("rmax_out", str(d.fft_cfg.get('rmax_out', 10))),
                ("bkg_slope", str(pre_slope)),
                ("bkg_flatten", '1' if d.bkg_cfg.get('flatten', True) else '0'),
                ("bkg_z", elem),
                ("fft_dk", str(d.fft_cfg.get('dk', 1))),
                ("bkg_nc0", str(nc0)),
                ("merge_weight", '1'),
                ("is_nor", '0'),
                ("bft_dr", str(d.bft_cfg.get('dr', 0.0))),
                ("bkg_spl2e", str(spl2e_val)),
                ("fft_pctype", "central"),
                ("i0_scale", '1'),
                ("bkg_clamp2", str(int(d.bkg_cfg.get('clamp2', 24)))),
                ("plotspaces", "any"),
                ("xdifile", ''),
                ("bkg_step", str(edge_step)),
                ("mark", '0'),
                ("i0_string", '1'),
                ("epsr", str(epsr_val)),
                ("xmax", str(d.energy[-1])),
                ("bkg_kwindow", d.bkg_cfg.get("kwindow", "hanning")),
                ("bkg_nc3", '0'),
                ("maxk", str(maxk_val)),
                ("fft_kwindow", d.fft_cfg.get("kwindow", "hanning")),
                ("chi_column", ''),
                ("ln", '0'),
                ("tag", g),
                ("bft_rmin", str(d.bft_cfg.get('rmin', 1))),
                ("is_merge", ''),
                ("fft_edge", "k"),
                ("is_kev", '0'),
                ("bkg_int", str(pre_intercept)),
                ("energy_string", f"{g}.1"),
                ("is_fit", '0'),
                ("datagroup", g),
                ("is_pixel", '0'),
                ("from_yaml", '0'),
                ("unreadable", '0'),
                ("bkg_kw", str(d.bkg_cfg.get('kw', 2))),
                ("numerator", "$2"),
                ("nidp", str(nidp_val)),
                ("bkg_dk", str(int(d.bkg_cfg.get('dk', 1)))),
                ("update_data", '0'),
                ("bft_rwindow", d.bft_cfg.get("rwindow", "hanning")),
                ("is_special", '0'),
                ("npts", str(npts)),
                ("energy", "$1"),
                ("titles", []),
                ("bkg_e0_fraction", '0.5'),
                ("bkg_fitted_step", str(edge_step)),
                ("read_as_raw", '0'),
                ("xmu_string", f"({g}.2) / (1)"),
                ("xmin", str(d.energy[0])),
                ("bkg_nc2", str(nc2)),
                ("signal_string", f"{g}.2"),
                ("bkg_fixstep", '0'),
                ("bkg_nc1", str(nc1)),
                ("nknots", str(nknots_val)),
                ("update_bkg", '1'),
                ("epsk", str(epsk_val)),
                ("daq", ''),
                ("bkg_spl1", str(d.bkg_cfg.get('spl1', 0.0))),
                ("forcekey", '0'),
                ("beamline", ''),
                ("fft_pc", '0'),
                ("update_bft", '1'),
                ("annotation", ''),
                ("bkg_stan", "None"),
                ("bkg_eshift", str(d.bkg_eshift)),
            ]
            items = []
            for k, v in args_list:
                items.append(k)
                items.append(v)
            lines.append("@args = " + self._perl_array(items, indent=0) + ";\n")

            x_list = [f"'{float(v)!r}'" for v in d.energy]
            y_list = [f"'{float(v)!r}'" for v in d.xmu]
            lines.append("@x = " + self._perl_array(x_list, indent=0, raw=True) + ";\n")
            lines.append("@y = " + self._perl_array(y_list, indent=0, raw=True) + ";\n")
            i0_list = ["'1'"] * npts
            lines.append("@i0 = " + self._perl_array(i0_list, indent=0, raw=True) + ";\n")
            signal_list = [f"'{float(v)!r}'" for v in d.xmu]
            lines.append("@signal = " + self._perl_array(signal_list, indent=0, raw=True) + ";\n")
            lines.append("[record]   # create object and set arrays in ifeffit\n\n")

        lines.append("@journal = ();\n\n")
        lines.append("1;\n\n\n")
        lines.append("# Local Variables:\n")
        lines.append("# truncate-lines: t\n")
        lines.append("# End:\n")

        raw = "".join(lines)
        with gzip.open(fname, "wb") as f:
            f.write(raw.encode("ascii"))
        print(f"  [OK] {fname.name} (gzipped Perl format, {len(self.data_list)} records)")

    def write_summary(self):
        fname = self.output_dir / "summary.txt"
        lines = ["=" * 70]
        lines.append("Zeus Processing Summary")
        lines.append("=" * 70)
        lines.append("")
        for d in self.data_list:
            lines.append(f"Dataset: {d.name}")
            lines.append(f"  Element: {d.elem_cfg['edge']}-edge (Z={d.z})")
            lines.append(f"  E0: {d.e0:.3f} eV  (tabulated: {d.e0_tabulated:.1f} eV)")
            lines.append(f"  Edge step: {d.edge_step:.6f}")
            lines.append(f"  Pre-edge: slope={d.pre_slope:.6f}, intercept={d.pre_intercept:.6f}")
            if hasattr(d, 'nknots') and d.nknots:
                lines.append(f"  Background spline knots: {d.nknots}")
            if d.k is not None and len(d.k) > 0:
                lines.append(f"  k-range: {d.k[0]:.3f} - {d.k[-1]:.3f} A^-1")
            if d.r is not None and len(d.r) > 0:
                max_idx = np.argmax(d.chir_mag)
                lines.append(f"  Max |chi(R)| at R = {d.r[max_idx]:.3f} A (mag={d.chir_mag[max_idx]:.4f})")
            lines.append("")
        with open(fname, "w", encoding="utf-8") as f:
            f.write("\n".join(lines))
        print(f"  [OK] {fname.name}")

    def write_all(self):
        self.write_athena_prj()
        self.write_chik_files()
        if self.data_list:
            sample = self.data_list[0]
            if sample.norm is not None:
                self.write_marked_nor()
            if sample.chik2 is not None:
                self.write_marked_chik2()
                self.write_marked_chik3()
            if sample.chir_mag is not None:
                self.write_marked_chir_mag()
        self.write_summary()
