import json
import os
import subprocess

import numpy as np

BATCH_SCRIPT_TEMPLATE = r"""#!perl
BEGIN { $ENV{DEMETER_FORCE_IFEFFIT} = 1; }
use strict; use warnings;
use Demeter;
use JSON qw(decode_json);
$| = 1;

my $json_file = shift;
open(my $jfh, '<', $json_file) or die "Cannot read $json_file";
my $json_text; { local $/; $json_text = <$jfh>; } close($jfh);
my $datasets = eval { decode_json($json_text) } || die "Cannot decode JSON";

print "===ZEUS_DEMETER_BATCH_BEGIN===\n";
for my $ds (@$datasets) {
    my $name = $ds->{name};

    # Write data to temp file (most reliable loading method)
    my $tmpfile = "_dem_${name}.dat";
    open(my $tfh, '>', $tmpfile) or die "Cannot write $tmpfile";
    for (my $i = 0; $i < @{$ds->{energy}}; $i++) {
        printf $tfh "%.14g %.14g\n", $ds->{energy}[$i], $ds->{xmu}[$i];
    }
    close($tfh);

    my $data = Demeter::Data->new(file => $tmpfile, name => $name);

    my %cfg = %{$ds->{cfg}};

    $data->bkg_pre1($cfg{pre1} // -150);
    $data->bkg_pre2($cfg{pre2} // -30);
    $data->bkg_nnorm($cfg{nnorm} // 3);
    $data->bkg_nor1($cfg{nor1} // 150);
    $data->bkg_nor2($cfg{nor2} // -100);
    $data->bkg_rbkg($cfg{rbkg} // 1.0);
    $data->bkg_kw($cfg{kw} // 2);
    $data->bkg_dk($cfg{dk} // 1.0);
    $data->bkg_kwindow($cfg{kwindow} // 'hanning');
    $data->bkg_clamp1($cfg{clamp1} // 0);
    $data->bkg_clamp2($cfg{clamp2} // 24);
    $data->bkg_nclamp($cfg{nclamp} // 5);
    $data->bkg_flatten(1);

    # Let Demeter determine E0 via default initialize_e0 (derivative method)
    $data->normalize;

    # FFT parameters
    $data->fft_kmin($cfg{fft_kmin} // 3.0);
    $data->fft_dk($cfg{fft_dk} // 1.0);
    $data->fft_kwindow($cfg{fft_kwindow} // 'hanning');
    $data->fft_edge('K');
    $data->rmax_out($cfg{rmax_out} // 10);

    $data->bft_rmin($cfg{bft_rmin} // 1.0);
    $data->bft_rmax($cfg{bft_rmax} // 3.0);
    $data->bft_dr($cfg{bft_dr} // 0.2);
    $data->bft_rwindow($cfg{bft_rwindow} // 'hanning');

    $data->autobk;

    my $kmax = $cfg{fft_kmax};
    if (!defined $kmax || $kmax eq '' || $kmax <= 0) {
        # Use Demeter's auto-resolved value (spl2 - 2, matching Athena export)
        $kmax = $data->bkg_spl2 - 2;
    }
    $data->fft_kmax($kmax);
    $data->fft;

    # Output results
    printf "name=%s\n", $name;
    printf "e0=%.14g\n", $data->bkg_e0;
    printf "edge_step=%.14g\n", $data->bkg_step;
    printf "nknots=%d\n", $data->nknots // 0;
    printf "npts=%d\n", $data->npts;
    printf "pre_slope=%.14g\n", $data->bkg_slope;
    printf "pre_offset=%.14g\n", $data->bkg_int;
    printf "bkg_nc0=%.14g\n", $data->bkg_nc0;
    printf "bkg_nc1=%.14g\n", $data->bkg_nc1;
    printf "bkg_nc2=%.14g\n", $data->bkg_nc2;
    printf "spl2=%.14g\n", $data->bkg_spl2;

    sub pa {
        my ($n, $arr) = @_;
        print "$n:" . join(",", map { sprintf("%.12e", $_) } @$arr) . "\n";
    }
    pa("norm", [$data->get_array('norm')]);
    pa("flat", [$data->get_array('flat')]);
    pa("pre",  [$data->get_array('pre_edge')]);
    pa("dmude", [$data->get_array('dmude')]);
    pa("d2mude", [$data->get_array('d2mude')]);
    pa("k",    [$data->get_array('k')]);
    pa("chi",  [$data->get_array('chi')]);
    pa("bkg",  [$data->get_array('bkg')]);
    pa("r",    [$data->get_array('r')]);
    pa("chir_mag", [$data->get_array('chir_mag')]);
    pa("chir_re",  [$data->get_array('chir_re')]);
    pa("chir_im",  [$data->get_array('chir_im')]);
    pa("chir_pha", [$data->get_array('chir_pha')]);
    pa("win",  [$data->get_array('win')]);
    print "===END_RECORD===\n";
    unlink $tmpfile;
}
print "===ZEUS_DEMETER_BATCH_END===\n";
"""


def get_demeter_config(config):
    perl_path = config.get("perl_path", "")
    if not perl_path or not os.path.exists(perl_path):
        return None, "perl_path not configured"
    demeter_base = os.path.dirname(os.path.dirname(os.path.dirname(perl_path)))
    c_bin = os.path.join(demeter_base, "c", "bin")
    gnuplot_bin = os.path.join(c_bin, "gnuplot", "bin")
    if not os.path.exists(c_bin):
        alt_base = os.path.dirname(os.path.dirname(perl_path))
        c_bin = os.path.join(alt_base, "c", "bin")
        gnuplot_bin = os.path.join(c_bin, "gnuplot", "bin")
        if not os.path.exists(c_bin):
            return None, f"cannot find c/bin directory near {perl_path}"
    env = os.environ.copy()
    env.update({
        "PATH": gnuplot_bin + ";" + c_bin + ";" + os.path.join(demeter_base, "perl", "site", "bin") + ";" + env.get("PATH", ""),
        "IFEFFIT_DIR": os.path.join(demeter_base, "c", "share", "ifeffit"),
        "DEMETER_BASE": demeter_base,
        "APPDATA": os.path.abspath("."),
        "HOME": os.path.abspath("."),
        "PGPLOT_DEV": "/NULL",
        "DEMETER_FORCE_IFEFFIT": "1",
    })
    return perl_path, env


def _parse_batch_output(stdout):
    results = {}
    current = None
    for line in stdout.split("\n"):
        line = line.strip()
        if not line or line.startswith("%PGPLOT") or "Demeter version" in line:
            continue
        if "===ZEUS_DEMETER_BATCH_BEGIN===" in line or "===ZEUS_DEMETER_BATCH_END===" in line:
            continue
        if line == "===END_RECORD===":
            if current is not None and current.get("name"):
                results[current["name"]] = current
            current = None
            continue
        if current is None:
            current = {}
        if ":" in line:
            name, values_str = line.split(":", 1)
            if name == "name":
                current["name"] = values_str
            else:
                values = np.array([float(v) for v in values_str.split(",") if v.strip()])
                current[name] = values
        elif "=" in line:
            parts = line.split("=", 1)
            if len(parts) == 2:
                key = parts[0].strip()
                if key == "name":
                    current["name"] = parts[1].strip()
                else:
                    current[key] = float(parts[1].strip())
    if current is not None and current.get("name") and current["name"] not in results:
        results[current["name"]] = current
    return results


def normalize_batch(datasets):
    perl_path, env = get_demeter_config(datasets[0]["config"])
    if perl_path is None:
        raise RuntimeError(f"Demeter backend unavailable: {env}")

    batch_input = []
    for ds in datasets:
        name = ds["name"]
        energy = ds["energy"]
        xmu = ds["xmu"]
        fft_cfg = ds["fft_cfg"]
        elem_cfg = ds["elem_cfg"]

        z = elem_cfg.get("z", 26)
        recommended_kmax = max(z * 0.5, 3.0)
        kmax_cfg = fft_cfg.get("kmax", -2.0)
        kmax_val = 0 if kmax_cfg <= 0 else float(kmax_cfg)

        ds_cfg = {
            "pre1": -150, "pre2": -30, "nnorm": 3,
            "nor1": 150, "nor2": -100,
            "rbkg": 1, "kw": 2, "dk": 1, "kwindow": "hanning",
            "clamp1": 0, "clamp2": 24, "nclamp": 5,
            "fft_kmin": 3, "fft_dk": 1, "fft_kwindow": "hanning",
            "rmax_out": 10, "bft_rmin": 1, "bft_rmax": 3,
            "bft_dr": 0.2, "bft_rwindow": "hanning",
            "fft_kmax": kmax_val, "recommended_kmax": recommended_kmax,
        }
        batch_input.append({
            "name": name,
            "energy": [float(x) for x in energy],
            "xmu": [float(x) for x in xmu],
            "cfg": ds_cfg,
        })

    tmp_json = "_dem_input.json"
    with open(tmp_json, "w", encoding="utf-8") as f:
        json.dump(batch_input, f)

    tmp_script = "_dem_script.pl"
    with open(tmp_script, "w", encoding="ascii") as f:
        f.write(BATCH_SCRIPT_TEMPLATE)

    try:
        proc = subprocess.run(
            [perl_path, tmp_script, tmp_json],
            capture_output=True, text=True, timeout=300, env=env,
        )
        if proc.returncode != 0:
            lines = [line for line in proc.stderr.split("\n") if line.strip() and "%PGPLOT" not in line]
            if lines:
                raise RuntimeError(f"Demeter error: {lines[-1]}")
        if "===ZEUS_DEMETER_BATCH_BEGIN===" not in proc.stdout:
            raise RuntimeError(f"Demeter produced no valid output:\n{proc.stdout[:500]}")
        return _parse_batch_output(proc.stdout)
    finally:
        for f in [tmp_script, tmp_json]:
            try:
                os.unlink(f)
            except OSError:
                pass


def normalize(energy, xmu, bkg_cfg, fft_cfg, bft_cfg, config):
    """Single-dataset entry point (calls batch internally)."""
    datasets = [{"name": "data", "energy": energy, "xmu": xmu,
                 "elem_cfg": {"e0": bkg_cfg.get("e0", 0), "z": 26},
                 "bkg_cfg": bkg_cfg, "fft_cfg": fft_cfg,
                 "bft_cfg": bft_cfg, "config": config}]
    results = normalize_batch(datasets)
    return results.get("data", {})
