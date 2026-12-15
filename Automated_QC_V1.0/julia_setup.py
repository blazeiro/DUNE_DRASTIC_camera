import os
from pathlib import Path

def julia_worker(in_q, out_q):
    os.environ["PYTHON_JULIAPKG_PROJECT"] = str(Path(__file__).resolve().parent / "DRASTIC-Copy")
    os.environ["PYTHON_JULIAPKG_OFFLINE"] = "yes"
    from juliacall import Main as jl
    print(jl.seval("Base.active_project()"))

    jl.seval("using DRASTIC")
    jl.include(str(Path(__file__).resolve().parent / "prelim_analysis.jl"))
    print("Julia setup complete")

    #outdir = r"C:\Users\CRP-HERO\Documents\AnodeQC\161126_full_anode_test"
    while True:
        path = in_q.get()
        
        if path is None:
            break
        try:
            outdir = os.path.dirname(path)
            out = jl.indiv_photo_analysis_new(str(path),str(outdir))
            out_q.put(("ok", str(out)))
        except Exception as e:
            out_q.put(("err", f"{path}: {e}"))
