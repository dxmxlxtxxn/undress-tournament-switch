"""extract.py structs.dump DATADIR OUT.pickle : disassemble every D3D11 program (Windows' own d3dcompiler) and count what they use"""
import sys, os, struct, ctypes, collections, re, pickle
sys.path.insert(0, os.environ["GLES_TOOLS"])
import typetree
from serfile import SerFile
from shaderblob import segments, entries
from convert_shaders import subprograms
D = ctypes.WinDLL("d3dcompiler_47.dll")
def disasm(b):
    p = ctypes.c_void_p(); r = D.D3DDisassemble(b, ctypes.c_size_t(len(b)), 0x80, None, ctypes.byref(p))
    assert r == 0, hex(r & 0xffffffff)
    vt = ctypes.cast(ctypes.cast(p, ctypes.POINTER(ctypes.c_void_p))[0], ctypes.POINTER(ctypes.c_void_p))
    q = ctypes.WINFUNCTYPE(ctypes.c_void_p, ctypes.c_void_p)(vt[3])(p); n = ctypes.WINFUNCTYPE(ctypes.c_size_t, ctypes.c_void_p)(vt[4])(p)
    s = ctypes.string_at(q, n).rstrip(b"\0").decode("latin1"); ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)(vt[2])(p); return s
T = typetree.load(sys.argv[1], 48); ops = collections.Counter(); uniq = {}; other = collections.Counter()
for f in sorted(os.listdir(sys.argv[2])):
    S = SerFile(open(os.path.join(sys.argv[2], f), "rb").read())
    for o in S.objs:
        if o[4] != 48: continue
        v, _ = typetree.read(T, S.get(o)); segs = segments(v, v["platforms"].index(4)); E = entries(segs)
        for i, (s, a, l) in enumerate(E):
            b = segs[s][a:a + l]; j = b.find(b"DXBC")
            if j < 0: other[f"no DXBC"] += 1; continue
            n = struct.unpack_from("<I", b, j + 24)[0]; c = b[j:j + n]
            if c not in uniq: uniq[c] = disasm(c)
for t in uniq.values():
    for l in t.splitlines():
        m = re.match(r"\s*(?:\d+:\s*)?([a-z_]\w*)", l)
        if m and not l.startswith("//"): ops[m[1]] += 1
print("unique programs", len(uniq), "entries without code", dict(other)); print(dict(ops.most_common()))
pickle.dump(uniq, open(sys.argv[3], "wb"))
