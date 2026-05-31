import numpy as np

from zeus.config import CFG, get_elem_cfg


class XAFSData:
    def __init__(self, name, energy, xmu, elem_cfg=None, bkg_cfg=None, fft_cfg=None, bft_cfg=None):
        self.name = name
        self.energy = energy
        self.xmu = xmu
        self.elem_cfg = elem_cfg or get_elem_cfg(energy)
        self.bkg_cfg = bkg_cfg or CFG["bkg"]
        self.fft_cfg = fft_cfg or CFG["fft"]
        self.bft_cfg = bft_cfg or CFG["bft"]

        self.e0_tabulated = self.elem_cfg["e0"]
        self.z = self.elem_cfg["z"]
        self.edge = self.elem_cfg["edge"]

        self.bkg_eshift = self.bkg_cfg.get("eshift", 0.0)
        self.e0 = None
        self.pre_slope = None
        self.pre_intercept = None
        self.norm_coeffs = None
        self.edge_step = None
        self.norm = None
        self.flat = None
        self.fbkg = None
        self.nbkg = None
        self.pre = None
        self.deriv = None
        self.sec = None
        self.nder = None
        self.nsec = None

        self.k = None
        self.chi = None
        self.mu0 = None
        self.chiee = None
        self.win = None
        self.chik = None
        self.chik2 = None
        self.chik3 = None

        self.r = None
        self.chir_re = None
        self.chir_im = None
        self.chir_mag = None
        self.chir_pha = None
        self.rwin = None
        self.dph = None

        self.bkg_nc0 = None
        self.bkg_nc1 = None
        self.bkg_nc2 = None
        self.bkg_spl2_val = None
        self.bkg_spl2e_val = None

        self.nknots = None
        self.fft_kmin_val = None
        self.fft_kmax_val = None

        self._processed = False

    def load_result(self, result):
        self.e0 = result.get('e0', 0.0)
        self.edge_step = result.get('edge_step', 0.0)
        self.norm = result.get('norm', np.zeros_like(self.energy))
        self.flat = result.get('flat')
        self.fbkg = None
        self.nbkg = self.norm * self.edge_step
        self.pre = result.get('pre', np.zeros_like(self.energy))
        self.deriv = result.get('dmude')
        self.sec = result.get('d2mude')
        self.pre_slope = result.get('pre_slope', 0.0)
        self.pre_intercept = result.get('pre_offset', 0.0)
        self.bkg_nc0 = result.get('norm_c0', 0.0)
        self.bkg_nc1 = result.get('norm_c1', 0.0)
        self.bkg_nc2 = result.get('norm_c2', 0.0)
        self.mu0 = result.get('bkg')
        self.k = result.get('k')
        self.chi = result.get('chi')
        self.nknots = int(result.get('nknots', 0))
        self.r = result.get('r')
        self.chir_mag = result.get('chir_mag')
        self.chir_re = result.get('chir_re')
        self.chir_im = result.get('chir_im')
        self.chir_pha = result.get('chir_pha')
        self.win = result.get('win')
        if self.k is not None and len(self.k) > 0:
            self.chik = self.k * self.chi
            self.chik2 = self.k ** 2 * self.chi
            self.chik3 = self.k ** 3 * self.chi
            e_shifted = self.energy + self.bkg_eshift
            self.bkg_spl2_val = float(self.k[-1])
            self.bkg_spl2e_val = float(e_shifted[-1] - self.e0)
        e_shifted = self.energy + self.bkg_eshift
        if self.norm is not None:
            self.nder = np.gradient(self.norm, e_shifted)
            self.nsec = np.gradient(self.nder, e_shifted)
        if self.k is not None and len(self.k) > 0:
            recommended_kmax = max(self.z * 0.5, 3.0)
            self.fft_kmin_val = self.fft_cfg.get("kmin", 3.0)
            self.fft_kmax_val = recommended_kmax - 2.0
            self.chik_kmax_val = self.k[-1]
        self._processed = True
