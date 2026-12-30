"""parameter names of a D3D11 program (Unity 2022.3 parameter blobs)"""
import struct
from dxbc_es import Shader, Bad
K = {0: "f", 1: "i", 2: "f", 3: "f", 4: "u"}
class R:
    def __init__(s, b): s.b, s.i = b, 0
    def u(s): s.i += 4; return struct.unpack_from("<I", s.b, s.i - 4)[0]
    def t(s): n = s.u(); v = s.b[s.i:s.i + n].decode(); s.i += (n + 3) // 4 * 4; return v
def blob(b):
    r = R(b); r.u(); cbs = {}; bind = {}; tex = {}
    for _ in range(r.u()):
        n = r.t(); r.u(); L = cbs.setdefault(n, [])
        for _ in range(r.u()): nm = r.t(); ty, rows, cols, mat, arr, ix = (r.u() for _ in range(6)); L.append((ix, nm, "m" if mat else K[ty], rows if mat else 1, cols, arr))
        if r.u(): raise Bad("struct parameters")
    for _ in range(r.u()):
        nm = r.t(); ty = r.u(); ix = r.u(); r.u()
        if ty == 0: r.u(); tex[ix] = nm
        elif ty == 1: bind[nm] = ix
    if r.i != len(b): raise Bad("parameter blob")
    return cbs, bind, tex
def shader(txt, q, N, b):
    cbs = {}
    for c in q["m_ConstantBuffers"]:
        cbs.setdefault(N[c["m_NameIndex"]], []).extend([(m["m_Index"], N[m["m_NameIndex"]], "m", m["m_RowCount"], 4, m["m_ArraySize"]) for m in c["m_MatrixParams"]] + [(m["m_Index"], N[m["m_NameIndex"]], K[m["m_Type"]], 1, m["m_Dim"], m["m_ArraySize"]) for m in c["m_VectorParams"]])
    bind = {N[x["m_NameIndex"]]: x["m_Index"] for x in q["m_ConstantBufferBindings"]}; tex = {x["m_Index"]: N[x["m_NameIndex"]] for x in q["m_TextureParams"]}
    c2, b2, t2 = blob(b); [cbs.setdefault(k, []).extend(L) for k, L in c2.items()]; bind.update(b2); tex.update(t2)
    return Shader(txt, {bind[k]: L for k, L in cbs.items() if k in bind}, tex)
