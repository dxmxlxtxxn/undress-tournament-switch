"""dx_convert.py structs.dump DATADIR OUTDIR ENGINE_VERSION PROGRAMS.pickle : Direct3D 11 programs of a Windows build -> OpenGL ES 3.1, plus the player settings nx-unity needs"""
import sys, os, struct, re, pickle, collections
H = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [H, os.environ["GLES_TOOLS"]]
import typetree
from serfile import SerFile
from shaderblob import segments, entries, lz4_store
from dxbc_es import Shader, Bad
from glsl_es import PREC
import dxparams
D3D11, GLES3 = 4, 9
HEAD = "#define UNITY_SUPPORTS_UNIFORM_LOCATION 1\n#define UNITY_LOCATION(x) layout(location = x)\n"
STUB_V, STUB_F = "void main() { gl_Position = vec4(0.0); }", "void main() { }"
DIM = {"sampler2D": 4, "sampler3D": 6, "samplerCube": 8, "sampler2DArray": 10, "sampler2DMS": 5}
SAMP = re.compile(r"UNITY_LOCATION\(\d+\) uniform highp (\w+) (\w+);\n"); UNI = re.compile(r"^uniform ((?:[iu]?vec\d)|float|int|uint) (\w+)(?:\[(\d+)\])?;", re.M)
VAR = re.compile(r"^(flat )?(in|out) highp (\w+) (vs_\w+);$", re.M)
stat = collections.Counter(); LINK = {}
def link(vs, fs):
    """one GL program from two stages: matching varyings, shared texture units -> (text, [(texture, unit, dim)], uniforms)"""
    o = {m[4]: m[3] for m in VAR.finditer(vs) if m[2] == "out"}
    for m in list(VAR.finditer(fs)):
        fl, _, t, n = m.groups()
        if n not in o:
            fs = fs.replace(m[0], "", 1); a = m[0].index(n); fs = re.sub(r"\b%s\b" % n, f"{t}(0)", fs); stat["varying without source"] += 1; continue
        if o[n] != t:
            w = {"f": 1, "i": 1, "u": 1}.get(t[0], int(t[-1])) if not t[-1].isdigit() else int(t[-1]); fs = fs.replace(m[0], "@@", 1); fs = re.sub(r"\b%s\b" % n, n + "." + "xyzw"[:w], fs).replace("@@", f"{fl or ''}in highp {o[n]} {n};", 1); stat["varying width"] += 1
        if fl: vs = re.sub(r"^out highp (\w+) %s;$" % n, r"flat out highp \1 %s;" % n, vs, flags=re.M)
    unit = {}; tex = []
    kinds = {}
    for s in (vs, fs):
        for m in SAMP.finditer(s): kinds[m[2]] = m[1]
    for n in sorted(kinds, key=lambda n: n.startswith("hlslcc_zcmp")):
        b = n.replace("hlslcc_zcmp", ""); k = kinds[n].replace("Shadow", "")
        if b not in unit: unit[b] = len(unit); tex.append((b, unit[b], DIM[k]))
        if n != b: unit[n] = len(unit)
    def loc(m):
        n, k = m[2], m[1]; r = f"UNITY_LOCATION({unit[n]}) uniform highp {k} {n};\n"; b = n.replace("hlslcc_zcmp", "")
        return (f"UNITY_LOCATION({unit[b]}) uniform highp {k.replace('Shadow', '')} {b};\n" if n != b and b not in kinds else "") + r
    vs, fs = SAMP.sub(loc, vs), SAMP.sub(loc, fs); uni = {}
    for s in (vs, fs):
        for m in UNI.finditer(s):
            c = int(m[3] or 0)
            if uni.setdefault(m[2], (m[1], c)) != (m[1], c): stat["uniform declared twice"] += 1; raise Bad("uniform mismatch " + m[2])
    return "".join(f"#ifdef {st}\n#version 310 es\n{HEAD}{PREC}{s}\n#endif\n" for st, s in (("VERTEX", vs), ("FRAGMENT", fs))), tex, uni
def S(t): b = t.encode(); return struct.pack("<I", len(b)) + b + bytes(-len(b) % 4)
VER = struct.pack("<I", 0x0c0a75ba)
def paramblob(tex, uni):
    off = 0; L = b""; n = 0
    for g, (t, c) in uni.items():
        mat = g.startswith("hlslcc_mtx4x4"); d = int(t[-1]) if t[-1].isdigit() else 1; off = off + 15 & ~15
        L += S(g.replace("hlslcc_mtx4x4", "")) + struct.pack("<6I", {"i": 1, "u": 4}.get(t[0], 0), 4 if mat else 1, d, int(mat), (c // 4 if c > 4 else 0) if mat else c, off); off += 16 * max(c, 1); n += 1
    b = VER + struct.pack("<I", 2) + S("") + struct.pack("<III", 0, 0, 0) + S("$Globals") + struct.pack("<II", off, n) + L + struct.pack("<I", 0)
    b += struct.pack("<I", len(tex) + 1) + b"".join(S(t) + struct.pack("<4I", 0, u, u, d) for t, u, d in tex) + S("$Globals") + struct.pack("<III", 1, 0, 0); return b
def progblob(src, kw, chan):
    b = VER + struct.pack("<6I", 3, 0, 0, 0, 0, len(kw)) + b"".join(S(k) for k in sorted(kw)); t = src.encode(); b += struct.pack("<I", len(t)) + t + bytes(-len(t) % 4); return b + struct.pack("<II", chan, 0)
def one_shader(v, U):
    k = v["platforms"].index(D3D11); segs = segments(v, k); E = [segs[s][a:a + l] for s, a, l in entries(segs)]; PF = v["m_ParsedForm"]; KW = [x.decode() for x in PF["m_KeywordNames"]]; name = PF["m_Name"].decode()
    out = []; idx = {}
    def add(b):
        if b not in idx: idx[b] = len(out); out.append(b)
        return idx[b]
    for sub in PF["m_SubShaders"]:
        for q in sub["m_Passes"]:
            names = {x["second"]: x["first"].decode() for x in q["m_NameIndices"]}
            def stage(a, tier):
                P = q[a]; R = []; L = P["m_PlayerSubPrograms"]
                if tier >= len(L): return R
                for rec, pi in zip(L[tier], P["m_ParameterBlobIndices"][tier]):
                    b = E[rec["m_BlobIndex"]]; j = b.find(b"DXBC"); chan = 0
                    if j < 0: src = None
                    else:
                        n = struct.unpack_from("<I", b, j + 24)[0]; t = j + n + (-(j + n) % 4); chan = struct.unpack_from("<I", b, len(b) - 0 - 0 - len(b) + t)[0] if t + 4 <= len(b) else 0
                        try: src = dxparams.shader(U[b[j:j + n]], P["m_CommonParameters"], names, E[pi]).run()
                        except Bad as e: stat["stub: " + str(e)[:50]] += 1; print("  stub", name, a, str(e)[:80]); src = None
                    R.append((frozenset(rec["m_KeywordIndices"]), src, chan, rec["m_ShaderRequirements"]))
                return R
            tiers = []; pbi = []; geo = any(q["progGeometry"]["m_PlayerSubPrograms"])
            for t in range(len(q["progVertex"]["m_PlayerSubPrograms"])):
                V, F = stage("progVertex", t), stage("progFragment", t); recs = []; pb = []; seen = set()
                best = lambda R, k: max((r for r in R if r[0] <= k), key=lambda r: len(r[0]), default=None)
                allv = frozenset().union(*[r[0] for r in V]) if V else frozenset(); allf = frozenset().union(*[r[0] for r in F]) if F else frozenset()
                keys = {a[0] | b[0] for a in V for b in F if (a[0] & allf) <= b[0] and (b[0] & allv) <= a[0]} if F else {a[0] for a in V}
                for key in sorted(keys, key=lambda s: (len(s), sorted(s))):
                    a, b = best(V, key), best(F, key)
                    text, tex, uni = link((a and a[1]) or STUB_V, (b and b[1]) or STUB_F); LINK.setdefault(text, name)
                    recs.append({"m_BlobIndex": add(progblob(text, [KW[i] for i in key], a[2] if a else 0)), "m_KeywordIndices": sorted(key), "m_ShaderRequirements": (a[3] if a else 0) | (b[3] if b else 0), "m_GpuProgramType": 3}); pb.append(add(paramblob(tex, uni))); stat["programs"] += 1
                tiers.append(recs); pbi.append(pb)
            P = q["progVertex"]; empty = {x: [] for x in P["m_CommonParameters"]}; ms = sorted(set(P["m_SerializedKeywordStateMask"]) | set(q["progFragment"]["m_SerializedKeywordStateMask"]))
            P.update(m_PlayerSubPrograms=tiers, m_ParameterBlobIndices=pbi, m_CommonParameters=empty, m_SerializedKeywordStateMask=ms)
            for a in ("progFragment", "progGeometry", "progHull", "progDomain"): q[a].update(m_PlayerSubPrograms=[], m_ParameterBlobIndices=[], m_CommonParameters={x: [] for x in empty})
            q["m_NameIndices"] = []; q["m_Platforms"] = bytes([GLES3]); q["m_ProgramMask"] = 6
    body = bytearray(4 + 12 * len(out)); struct.pack_into("<I", body, 0, len(out))
    for i, b in enumerate(out): struct.pack_into("<III", body, 4 + 12 * i, len(body), len(b), 0); body += b
    c = lz4_store(bytes(body)); v.update(platforms=type(v["platforms"])([GLES3]), offsets=[[0]], compressedLengths=[[len(c)]], decompressedLengths=[[len(body)]], compressedBlob=c, stageCounts=[1])
def upgrade(T, c, b, ver):
    """2022.3.32 settings -> 2022.3.56 layout: each class gained one field"""
    f = {141: "m_AuthToken", 129: "audioSpatialExperience"}[c]; p = 0
    for k in T.kids:
        if k.name == f: break
        _, p = typetree.read(k, b, p)
    p += -p % 4; n = b[:p] + bytes(4) + b[p:]; v, e = typetree.read(T, n); assert e == len(n) and typetree.write(T, v, bytearray()) == n, (c, e, len(n)); return n
def main(dump, d, out, ver, programs):
    U = pickle.load(open(programs, "rb")); os.makedirs(out, exist_ok=True); T = {c: typetree.load(dump, c) for c in (48, 129, 141)}
    for f in sorted(os.listdir(d)):
        if f.endswith(".resS"): continue
        data = open(os.path.join(d, f), "rb").read(); Z = SerFile(data); new = {}; msg = []
        for o in Z.objs:
            if o[4] not in T: continue
            b = Z.get(o)
            if o[4] != 48: b = upgrade(T[o[4]], o[4], b, ver)
            v, p = typetree.read(T[o[4]], b); same = typetree.write(T[o[4]], v, bytearray()) == b
            if o[4] == 48: assert same; one_shader(v, U)
            elif not same: msg.append(f"class {o[4]} NOT understood"); continue
            elif o[4] == 141: msg.append(f"BuildSettings {v['m_Version']} APIs {v['m_GraphicsAPIs']}"); v["m_GraphicsAPIs"] = [11]; v["m_Version"] = ver.encode()
            else:
                msg.append(str({k: v.get(k) for k in ("androidUseSwappy", "gpuSkinning", "m_ActiveColorSpace", "m_MTRendering", "companyName", "productName", "bundleVersion", "insecureHttpOption", "qualitySettingsNames")})); v.update({k: type(v[k])(0) for k in ("androidUseSwappy", "gpuSkinning", "submitAnalytics") if v.get(k)})
            new[o[1]] = bytes(typetree.write(T[o[4]], v, bytearray()))
        r = Z.replace(new) if new else data; old = re.search(rb"20\d\d\.\d+\.\d+[fp]\d+", r[:120]); assert len(old[0]) == len(ver); r = r[:old.start()] + ver.encode() + r[old.end():]; SerFile(r)
        open(os.path.join(out, f), "wb").write(r); print(f, len(new), "objects changed", old[0].decode(), *msg)
    print(dict(stat), "distinct programs", len(LINK))
if __name__ == "__main__": main(*sys.argv[1:6])
