import re

_ELAM_EDGES = {
    1: ("H", 13.6, None, None, None),
    2: ("He", 24.6, None, None, None),
    3: ("Li", 54.7, 5.3, None, None),
    4: ("Be", 111.5, 8.0, 3.0, 3.0),
    5: ("B", 188.0, 12.6, 4.7, 4.7),
    6: ("C", 284.2, 18.0, 7.2, 7.2),
    7: ("N", 409.9, 37.3, 17.5, 17.5),
    8: ("O", 543.1, 41.6, 18.2, 18.2),
    9: ("F", 696.7, 45.0, 19.9, 19.9),
    10: ("Ne", 870.2, 48.5, 21.7, 21.6),
    11: ("Na", 1070.8, 63.5, 30.4, 30.5),
    12: ("Mg", 1303.0, 88.6, 49.6, 49.21),
    13: ("Al", 1559.0, 117.8, 72.9, 72.5),
    14: ("Si", 1839.0, 149.7, 99.8, 99.2),
    15: ("P", 2145.5, 189.0, 136.0, 135.0),
    16: ("S", 2472.0, 230.9, 163.6, 162.5),
    17: ("Cl", 2822.0, 270.0, 202.0, 200.0),
    18: ("Ar", 3205.9, 326.3, 250.6, 248.4),
    19: ("K", 3608.4, 378.6, 297.3, 294.6),
    20: ("Ca", 4038.5, 438.4, 349.7, 346.2),
    21: ("Sc", 4492.0, 498.0, 403.6, 398.7),
    22: ("Ti", 4966.0, 560.9, 460.2, 453.8),
    23: ("V", 5465.0, 626.7, 519.8, 512.1),
    24: ("Cr", 5989.0, 696.0, 583.8, 574.1),
    25: ("Mn", 6539.0, 769.1, 649.9, 638.7),
    26: ("Fe", 7112.0, 844.6, 719.9, 706.8),
    27: ("Co", 7709.0, 925.1, 793.2, 778.1),
    28: ("Ni", 8333.0, 1008.6, 870.0, 852.7),
    29: ("Cu", 8979.0, 1096.7, 952.3, 932.7),
    30: ("Zn", 9659.0, 1196.2, 1044.9, 1021.8),
    31: ("Ga", 10367.0, 1299.0, 1143.2, 1116.4),
    32: ("Ge", 11103.0, 1414.6, 1248.1, 1217.0),
    33: ("As", 11867.0, 1527.0, 1359.1, 1323.6),
    34: ("Se", 12658.0, 1652.0, 1474.3, 1433.9),
    35: ("Br", 13474.0, 1782.0, 1596.0, 1550.0),
    36: ("Kr", 14326.0, 1921.0, 1730.9, 1678.4),
    37: ("Rb", 15200.0, 2065.0, 1864.0, 1804.0),
    38: ("Sr", 16105.0, 2216.0, 2007.0, 1940.0),
    39: ("Y", 17038.0, 2373.0, 2156.0, 2080.0),
    40: ("Zr", 17998.0, 2532.0, 2307.0, 2223.0),
    41: ("Nb", 18986.0, 2698.0, 2465.0, 2371.0),
    42: ("Mo", 20000.0, 2866.0, 2625.0, 2520.0),
    43: ("Tc", 21044.0, 3043.0, 2793.0, 2677.0),
    44: ("Ru", 22117.0, 3224.0, 2967.0, 2838.0),
    45: ("Rh", 23220.0, 3412.0, 3146.0, 3004.0),
    46: ("Pd", 24350.0, 3604.0, 3330.0, 3173.0),
    47: ("Ag", 25514.0, 3806.0, 3524.0, 3351.0),
    48: ("Cd", 26711.0, 4018.0, 3727.0, 3538.0),
    49: ("In", 27940.0, 4238.0, 3938.0, 3730.0),
    50: ("Sn", 29200.0, 4465.0, 4156.0, 3929.0),
    51: ("Sb", 30491.0, 4698.0, 4380.0, 4132.0),
    52: ("Te", 31814.0, 4939.0, 4612.0, 4341.0),
    53: ("I", 33169.0, 5188.0, 4852.0, 4557.0),
    54: ("Xe", 34561.0, 5453.0, 5107.0, 4786.0),
    55: ("Cs", 35985.0, 5714.0, 5359.0, 5012.0),
    56: ("Ba", 37441.0, 5989.0, 5624.0, 5247.0),
    57: ("La", 38925.0, 6266.0, 5891.0, 5483.0),
    58: ("Ce", 40443.0, 6548.0, 6164.0, 5723.0),
    59: ("Pr", 41991.0, 6835.0, 6440.0, 5964.0),
    60: ("Nd", 43569.0, 7126.0, 6722.0, 6208.0),
    61: ("Pm", 45184.0, 7428.0, 7013.0, 6459.0),
    62: ("Sm", 46834.0, 7737.0, 7312.0, 6716.0),
    63: ("Eu", 48519.0, 8052.0, 7617.0, 6977.0),
    64: ("Gd", 50239.0, 8376.0, 7930.0, 7243.0),
    65: ("Tb", 51996.0, 8708.0, 8252.0, 7514.0),
    66: ("Dy", 53789.0, 9046.0, 8581.0, 7790.0),
    67: ("Ho", 55618.0, 9394.0, 8918.0, 8071.0),
    68: ("Er", 57486.0, 9751.0, 9264.0, 8358.0),
    69: ("Tm", 59390.0, 10116.0, 9617.0, 8648.0),
    70: ("Yb", 61332.0, 10486.0, 9978.0, 8944.0),
    71: ("Lu", 63314.0, 10870.0, 10349.0, 9244.0),
    72: ("Hf", 65351.0, 11271.0, 10739.0, 9561.0),
    73: ("Ta", 67416.0, 11682.0, 11136.0, 9881.0),
    74: ("W", 69525.0, 12100.0, 11544.0, 10207.0),
    75: ("Re", 71676.0, 12527.0, 11959.0, 10535.0),
    76: ("Os", 73871.0, 12968.0, 12385.0, 10871.0),
    77: ("Ir", 76111.0, 13419.0, 12824.0, 11215.0),
    78: ("Pt", 78395.0, 13880.0, 13273.0, 11564.0),
    79: ("Au", 80725.0, 14353.0, 13734.0, 11919.0),
    80: ("Hg", 83102.0, 14839.0, 14209.0, 12284.0),
    81: ("Tl", 85530.0, 15347.0, 14698.0, 12658.0),
    82: ("Pb", 88005.0, 15861.0, 15200.0, 13035.0),
    83: ("Bi", 90526.0, 16388.0, 15711.0, 13419.0),
    84: ("Po", 93105.0, 16939.0, 16244.0, 13814.0),
    85: ("At", 95730.0, 17493.0, 16785.0, 14214.0),
    86: ("Rn", 98404.0, 18049.0, 17337.0, 14619.0),
    87: ("Fr", 101137.0, 18639.0, 17907.0, 15031.0),
    88: ("Ra", 103922.0, 19237.0, 18484.0, 15444.0),
    89: ("Ac", 106755.0, 19840.0, 19083.0, 15871.0),
    90: ("Th", 109651.0, 20472.0, 19693.0, 16300.0),
    91: ("Pa", 112601.0, 21105.0, 20314.0, 16733.0),
    92: ("U", 115606.0, 21757.0, 20948.0, 17166.0),
    93: ("Np", 118669.0, 22427.0, 21600.0, 17610.0),
    94: ("Pu", 121791.0, 23104.0, 22266.0, 18057.0),
    95: ("Am", 124982.0, 23808.0, 22952.0, 18510.0),
    96: ("Cm", 128241.0, 24526.0, 23651.0, 18970.0),
    97: ("Bk", 131556.0, 25256.0, 24371.0, 19435.0),
    98: ("Cf", 134939.0, 26010.0, 25108.0, 19907.0),
}

_EDGE_INDEX = {"K": 1, "L1": 2, "L2": 3, "L3": 4}
_SEARCH_EDGES = ["K", "L1", "L2", "L3"]
_MAX_Z = max(_ELAM_EDGES.keys())


def _get_tabulated_energy(sym, edge):
    for z, rec in _ELAM_EDGES.items():
        if rec[0] == sym:
            idx = _EDGE_INDEX.get(edge)
            if idx:
                return rec[idx]
    return None


def _get_tabulated_energy_z(z, edge):
    if z not in _ELAM_EDGES:
        return None
    idx = _EDGE_INDEX.get(edge)
    if idx:
        return _ELAM_EDGES[z][idx]
    return None


def find_edge(e0):
    """Determine absorber element and edge from the E0 value by
    comparing to the Elam edge energy database.

    This implements the same algorithm as Demeter's
    ``Demeter::Data::Mu::find_edge`` method.

    Parameters
    ----------
    e0 : float
        The edge energy as measured (eV).

    Returns
    -------
    elem : str
        Element symbol, e.g. "Fe".
    edge : str
        Edge type, one of "K", "L1", "L2", "L3".
    """
    z_answer = 1
    edge_answer = "K"
    best_diff = 1e100

    for edge in _SEARCH_EDGES:
        idx = _EDGE_INDEX[edge]
        for z in range(1, _MAX_Z + 1):
            if z not in _ELAM_EDGES:
                continue
            cur = _ELAM_EDGES[z][idx]
            if cur is None:
                continue
            diff = abs(cur - e0)
            if diff > best_diff and cur > e0:
                break
            if diff < best_diff:
                best_diff = diff
                z_answer = z
                edge_answer = edge

    elem = _ELAM_EDGES[z_answer][0]

    elem, edge_answer = _apply_edge_preferences(elem, edge_answer)

    return elem, edge_answer


def _apply_edge_preferences(elem, edge):
    """Apply the same edge-symbol preference rules that Demeter uses.

    These rules resolve ambiguities when an edge energy happens to
    match two different edge/absorber pairs equally well.  For
    instance an Fe K edge (~7112 eV) is easily confused with an Nd L1
    edge (~7126 eV).  In common XAFS practice the K edge is much more
    likely, so we prefer Fe K to Nd L1.
    """
    prefs = [
        (("Fe", "K"), ("Nd", "L1")),
        (("Co", "K"), ("Sm", "L1")),
        (("Ni", "K"), ("Er", "L3")),
        (("Mn", "K"), ("Ce", "L1")),
        (("Bi", "L3"), ("Ir", "L1")),
        (("Se", "K"), ("Tl", "L3")),
        (("Rb", "K"), ("Pb", "L2")),
        (("Cr", "K"), ("Ba", "L1")),
        (("Pd", "K"), ("Bk", "L2")),
    ]
    for (preferred, deprecated) in prefs:
        if (elem, edge) == deprecated:
            return preferred
    return (elem, edge)


def get_elem_cfg_by_energy(energy):
    """Build a config dict with ``sym``, ``z``, ``edge``, ``e0``
    keys from an energy array."""
    if hasattr(energy, '__len__'):
        first = energy[0]
    else:
        first = float(energy)

    sym, edge = find_edge(first)
    z = _get_z_by_symbol(sym)
    e0 = _get_tabulated_energy_z(z, edge)
    if e0 is None:
        e0 = first
    return {"sym": sym, "z": z, "edge": edge, "e0": e0}


def _get_z_by_symbol(sym):
    for z, rec in _ELAM_EDGES.items():
        if rec[0] == sym:
            return z
    return 26


_ELEM_PATTERN = re.compile(
    r'(?:^|[^a-z])('
    r'H|He|Li|Be|B|C|N|O|F|Ne|Na|Mg|Al|Si|P|S|Cl|Ar|K|Ca|Sc|Ti|V|Cr|Mn|'
    r'Fe|Co|Ni|Cu|Zn|Ga|Ge|As|Se|Br|Kr|Rb|Sr|Y|Zr|Nb|Mo|Tc|Ru|Rh|Pd|Ag|'
    r'Cd|In|Sn|Sb|Te|I|Xe|Cs|Ba|La|Ce|Pr|Nd|Pm|Sm|Eu|Gd|Tb|Dy|Ho|Er|Tm|'
    r'Yb|Lu|Hf|Ta|W|Re|Os|Ir|Pt|Au|Hg|Tl|Pb|Bi|Po|At|Rn|Fr|Ra|Ac|Th|Pa|'
    r'U|Np|Pu|Am|Cm|Bk|Cf'
    r')(?:[^a-z]|$)', re.IGNORECASE,
)

# 宽松模式：元素符号后紧跟大写字母或数字，即嵌入化合物名中的情况
# （如 NiO 的 "Ni"、CoOOH 的 "Co"、Fe2O3 的 "Fe"）。
# 无 IGNORECASE：只匹配大写开头的元素符号，避免把 "cobalt" 之类误判为 Co。
_ELEM_PATTERN_LOOSE = re.compile(
    r'(?:^|[^A-Za-z])('
    r'H|He|Li|Be|B|C|N|O|F|Ne|Na|Mg|Al|Si|P|S|Cl|Ar|K|Ca|Sc|Ti|V|Cr|Mn|'
    r'Fe|Co|Ni|Cu|Zn|Ga|Ge|As|Se|Br|Kr|Rb|Sr|Y|Zr|Nb|Mo|Tc|Ru|Rh|Pd|Ag|'
    r'Cd|In|Sn|Sb|Te|I|Xe|Cs|Ba|La|Ce|Pr|Nd|Pm|Sm|Eu|Gd|Tb|Dy|Ho|Er|Tm|'
    r'Yb|Lu|Hf|Ta|W|Re|Os|Ir|Pt|Au|Hg|Tl|Pb|Bi|Po|At|Rn|Fr|Ra|Ac|Th|Pa|'
    r'U|Np|Pu|Am|Cm|Bk|Cf'
    r')(?=[A-Z0-9])',
)

_SKIP_SYMS = frozenset(
    "he be ne ar kr xe rn n o f c h p s b as se br sb te i at".split()
)


def guess_element_by_name(filename):
    """Try to extract the absorbing atom from the file name.

    Two regex passes are tried:

    1. strict -- the element symbol must be followed by a non-letter
       (matches names like ``Co_1.0V``, ``Ni-1``, ``Co3O4``, ``Ni-K_...``);
    2. loose -- the symbol must be followed by an uppercase letter or
       digit, i.e. embedded in a compound name (``NiO``, ``CoOOH``,
       ``Fe2O3``).
    """
    for pattern in (_ELEM_PATTERN, _ELEM_PATTERN_LOOSE):
        found = pattern.findall(filename)
        for sym in found:
            if sym.lower() in _SKIP_SYMS:
                continue
            for z, rec in _ELAM_EDGES.items():
                if rec[0] == sym:
                    edge = "K"
                    if (rec[3] is not None and rec[3] > 1000) or (rec[1] is not None and rec[1] > 1000):
                        edge = "K"
                    return {"sym": sym, "z": z, "edge": edge, "e0": rec[1]}
    return None


KNOWN_ELEMENTS = {}
for z, (sym, k, l1, l2, l3) in _ELAM_EDGES.items():
    KNOWN_ELEMENTS[sym] = {"sym": sym, "z": z, "edge": "K", "e0": k}
