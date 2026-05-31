import json
from pathlib import Path

from zeus.element import KNOWN_ELEMENTS, get_elem_cfg_by_energy, guess_element_by_name

CONFIG_PATH = Path(__file__).parent.parent / "config.json"


def load_config(path=None):
    if path is None:
        path = CONFIG_PATH
    with open(path, encoding="utf-8") as f:
        cfg = json.load(f)
    cfg.setdefault("bkg", {})
    cfg.setdefault("fft", {})
    cfg.setdefault("bft", {})
    cfg.setdefault("output", {})
    cfg.setdefault("elements", {})
    cfg.setdefault("rebin", {})
    cfg.setdefault("backend", "demeter")
    return cfg


CFG = load_config()


def get_backend():
    return CFG.get("backend", "demeter")


def get_elem_cfg(energy):
    return get_elem_cfg_by_energy(energy)


def guess_element(filename, energy=None):
    elem = guess_element_by_name(filename)
    if elem is not None:
        return elem
    if energy is not None:
        return get_elem_cfg_by_energy(energy)
    return KNOWN_ELEMENTS.get("Fe")
