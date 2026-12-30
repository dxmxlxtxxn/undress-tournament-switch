"""Shader model 4/5 (text from Windows' disassembler) -> GLSL ES. Registers are kept as raw bits (uvec4), so masks and integers survive moves."""
import re
C = "xyzw"
import struct
class Bad(Exception): pass
def icbv(x): return f"{struct.unpack('<I', struct.pack('<f', float(x)))[0] if '.' in x else int(x, 0) & 0xffffffff}u"
SIG = re.compile(r"^// (\S+)\s+(\d+)\s+([xyzw ]{4})\s+(\S+)\s+(\S+)\s+(\S+)")
OPER = re.compile(r"^(-?)(\|?)(-?)([a-zA-Z]+)(\d*)((?:\[[^\]]*\])*)(?:\.([xyzw]+))?\|?$")

def signature(txt, which):
    out, on = [], 0
    for l in txt.splitlines():
        if l.startswith("// ") and "signature:" in l: on = which in l
        elif on:
            m = SIG.match(l)
            if m and m[4] != "Register": out.append((m[1].upper(), int(m[2]), m[3].replace(" ", ""), m[4], m[5], m[6]))
    return out

def split(s):
    o, d, c = [], 0, ""
    for ch in s:
        d += ch in "([" ; d -= ch in ")]"
        if ch == "," and not d: o.append(c.strip()); c = ""
        else: c += ch
    return o + [c.strip()] if c.strip() else o

FLT1 = {"mov": "{0}", "rsq": "inversesqrt({0})", "sqrt": "sqrt({0})", "exp": "exp2({0})", "log": "log2({0})", "frc": "fract({0})", "round_ni": "floor({0})",
        "round_pi": "ceil({0})", "round_z": "trunc({0})", "round_ne": "roundEven({0})", "deriv_rtx": "dFdx({0})", "deriv_rty": "dFdy({0})",
        "deriv_rtx_coarse": "dFdx({0})", "deriv_rty_coarse": "dFdy({0})", "deriv_rtx_fine": "dFdx({0})", "deriv_rty_fine": "dFdy({0})", "rcp": "(1.0 / {0})",
        "add": "({0} + {1})", "mul": "({0} * {1})", "div": "({0} / {1})", "mad": "({0} * {1} + {2})", "min": "min({0}, {1})", "max": "max({0}, {1})"}
CMP = {"lt": ("f", "lessThan", "<"), "ge": ("f", "greaterThanEqual", ">="), "eq": ("f", "equal", "=="), "ne": ("f", "notEqual", "!="), "ilt": ("i", "lessThan", "<"), "ige": ("i", "greaterThanEqual", ">="),
       "ieq": ("i", "equal", "=="), "ine": ("i", "notEqual", "!="), "ult": ("u", "lessThan", "<"), "uge": ("u", "greaterThanEqual", ">=")}
INT = {"iadd": ("i", "({0} + {1})"), "imad": ("i", "({0} * {1} + {2})"), "imax": ("i", "max({0}, {1})"), "imin": ("i", "min({0}, {1})"), "umax": ("u", "max({0}, {1})"), "umin": ("u", "min({0}, {1})"),
       "and": ("u", "({0} & {1})"), "or": ("u", "({0} | {1})"), "xor": ("u", "({0} ^ {1})"), "not": ("u", "(~{0})"), "ineg": ("i", "(-{0})"),
       "ishl": ("i", "({0} << ({1} & 31))"), "ishr": ("i", "({0} >> ({1} & 31))"), "ushr": ("u", "({0} >> ({1} & 31u))")}
VEC = {"f": ("float", "vec"), "i": ("int", "ivec"), "u": ("uint", "uvec")}
def ty(t, n): return VEC[t][0] if n == 1 else VEC[t][1] + str(n)

class Shader:
    """txt: disassembly; cbs: {slot: [(byte offset, name, kind, rows, dim, array)]}; tex: {slot: (name, sampler slot)}"""
    def __init__(s, txt, cbs, tex):
        s.txt, s.cbs, s.tex = txt, cbs, tex; s.uni = {}; s.samp = {}; s.decl = []; s.body = []; s.temps = 0; s.idx = {}; s.icb = None; s.res = {}; s.cmp = set(); s.used = {}
        s.flt = set()
        s.code = [l.split("//")[0].rstrip() if not l.startswith("//") else "" for l in txt.splitlines()]; s.code = [l for l in s.code if l.strip()]
        s.stage = re.match(r"(\w\w)_", s.code[0].strip())[1]; s.sin = signature(txt, "Input signature"); s.sout = signature(txt, "Output signature")
    # ---- operands
    def cb(s, slot, idx, comps, t):
        m = re.fullmatch(r"(?:r(\d+)\.([xyzw])(?: \+ )?)?(\d+)?", idx) or s.bad("cb index " + idx)
        off = int(m[3] or 0); dyn = f"int({s.reg(f'r{m[1]}', m[2], 1, 'u')})" if m[1] else None; parts = []
        for c in comps:
            b = off * 16 + 4 * C.index(c); hit = None
            for o, name, kind, rows, dim, arr in s.cbs.get(slot, []):
                size = (rows * 16 if kind == "m" else 16) * max(arr, 1) if kind == "m" or arr > 1 else 4 * dim
                if o <= b < o + size: hit = (o, name, kind, rows, dim, arr)
            if not hit: s.bad(f"no parameter at cb{slot}[{idx}].{c}")
            o, name, kind, rows, dim, arr = hit
            if kind == "m":
                n = rows * max(arr, 1); g = "hlslcc_mtx4x4" + name; s.uni[g] = ("f", 4, n); r = (b - o) // 16; e = (f"{g}[{dyn} + {r}]" if dyn else f"{g}[{r}]", (b - o) % 16 // 4, 4, "f")
            elif arr > 1:
                s.uni[name] = (kind, dim, arr); r = (b - o) // 16; e = (f"{name}[{dyn} + {r}]" if dyn else f"{name}[{r}]", (b - o) % 16 // 4, dim, kind)
            else:
                if dyn: s.bad("indexed scalar parameter")
                s.uni[name] = (kind, dim, 0); e = (name, (b - o) // 4, dim, kind)
            parts.append(e)
        if len({p[0] for p in parts}) == 1:
            n, _, d, k = parts[0]; v = n + ("." + "".join(C[p[1]] for p in parts) if d > 1 else "")
            return s.cast(v if d > 1 or len(parts) == 1 else f"{ty(k, len(parts))}({v})", k, t, len(parts))
        return f"{ty(t, len(parts))}(" + ", ".join(s.cast(p[0] + ("." + C[p[1]] if p[2] > 1 else ""), p[3], t) for p in parts) + ")"
    def cast(s, v, a, b, n=1):
        if a == b: return v
        f = {"fu": "floatBitsToUint", "fi": "floatBitsToInt", "uf": "uintBitsToFloat", "if": "intBitsToFloat"}.get(a + b) or ty(b, n)
        return f"{f}({v})"
    def bits(s, v, n, t):            # raw register bits -> wanted type
        return {"u": v, "i": f"{ty('i', n)}({v})", "f": f"uintBitsToFloat({v})"}[t]
    def reg(s, r, c, n, t):
        if r not in s.flt: return s.bits(f"{r}.{c}", n, t)
        return {"f": f"{r}.{c}", "u": f"floatBitsToUint({r}.{c})", "i": f"floatBitsToInt({r}.{c})"}[t]
    def bad(s, m): raise Bad(m)
    def src(s, o, t, sel):           # sel: component numbers wanted, in order
        n = len(sel); o = o.strip()
        m = re.fullmatch(r"(-?)l\((.*)\)", o)
        if m:
            v = [x.strip() for x in m[2].split(",")]; v = [v[i % len(v)] if len(v) > 1 else v[0] for i in sel]
            def num(x):
                if t == "f":
                    if re.fullmatch(r"0x[0-9a-f]+", x):
                        q = struct.unpack("<f", struct.pack("<I", int(x, 16)))[0]
                        if q != q or abs(q) == float("inf") or 0 < abs(q) < 1.2e-38: return f"uintBitsToFloat({x}u)"
                        q = repr(float("%.9g" % q)); return f"({q})" if q[0] == "-" else q
                    if re.fullmatch(r"-?\d+|0x[0-9a-f]+", x): return f"uintBitsToFloat({int(x, 0) & 0xffffffff}u)" if int(x, 0) else "0.0"
                    if "#" in x or "inf" in x.lower() or "nan" in x.lower(): s.bad("special literal " + x)
                    return x
                if "." in x:
                    if float(x) == 0: return "0" + "u" * (t == "u")
                    return ("int(%s)" if t == "i" else "%s") % f"floatBitsToUint({x})"
                k = int(x, 0) & 0xffffffff; return f"{k}u" if t == "u" else (str(k - (1 << 32)) if k > 0x7fffffff else str(k)) if k != 0x80000000 else "(-2147483647 - 1)"
            v = [num(x) for x in v]; return v[0] if n == 1 else f"{ty(t, n)}({', '.join(v)})"
        m = OPER.match(o) or s.bad("operand " + o); neg = m[1] or m[3]; ab = "|" in o; k, num, ix, sw = m[4], m[5], re.findall(r"\[([^\]]*)\]", m[6]), m[7] or "xyzw"
        c = "".join(sw[0] if len(sw) == 1 else sw[i] for i in sel)
        if k == "cb": e = s.cb(int(num), ix[0], c, t)
        elif k == "r": e = s.reg(f"r{num}", c, n, t)
        elif k == "x": e = s.bits(f"x{num}[{s.index(ix[0])}].{c}", n, t)
        elif k == "icb": e = s.bits(f"icb[{s.index(ix[0])}].{c}", n, t)
        elif k == "v": e = s.reg(f"v{num}", c, n, t) if num else s.bad("operand " + o)
        else: s.bad("operand " + o)
        if ab: e = f"abs({e})"
        return f"(-{e})" if neg else e
    def index(s, i):
        m = re.fullmatch(r"(?:r(\d+)\.([xyzw])(?: \+ )?)?(\d+)?", i) or s.bad("index " + i)
        return " + ".join([f"int({s.reg(f'r{m[1]}', m[2], 1, 'u')})"] * bool(m[1]) + [m[3] or "0"])
    def dst(s, o):
        m = re.fullmatch(r"([a-zA-Z]+)(\d*)(\[[^\]]*\])?(?:\.([xyzw]+))?", o) or s.bad("dst " + o)
        if m[1] == "null": return None, [0]
        if m[1] == "oDepth": return "oDepth", [0]
        base = m[1] + m[2] + (f"[{s.index(m[3][1:-1])}]" if m[3] else ""); mask = m[4] or "xyzw"
        return base + ("" if mask == "xyzw" else "." + mask), [C.index(c) for c in mask]
    def put(s, o, e, t, sat=False, n=None):
        d, sel = s.dst(o)
        if d is None: return
        if sat: e = f"clamp({e}, 0.0, 1.0)"
        if n == 1 and len(sel) > 1: e = f"{ty(t, len(sel))}({e})"
        if d == "oDepth": s.body.append(f"gl_FragDepth = {s.bits2f(e, t)};"); return
        if d.split(".")[0] in s.flt:
            s.body.append(f"{d} = {e if t == 'f' else ty('f', len(sel)) + '(0.0)' if re.fullmatch(r'0u|uvec.\((0u(, )?)+\)', e) else 'uintBitsToFloat(' + (e if t == 'u' else ty('u', len(sel)) + '(' + e + ')') + ')'};"); return
        s.body.append(f"{d} = {dict(f='floatBitsToUint(%s)', i=ty('u', len(sel)) + '(%s)', u='%s')[t] % e};")
    def bits2f(s, e, t): return e if t == "f" else f"uintBitsToFloat({e})"
    # ---- sampling
    KIND = {"texture2d": ("sampler2D", 2), "texture3d": ("sampler3D", 3), "texturecube": ("samplerCube", 3), "texture2darray": ("sampler2DArray", 3), "texture2dms": ("sampler2DMS", 2)}
    def tx(s, t, cmp=False):
        k = int(re.match(r"t(\d+)", t)[1]); kind, n = s.KIND.get(s.res[k], (None, 0)); kind or s.bad("resource " + str(s.res[k])); name = s.tex.get(k) or s.bad(f"no texture name for t{k}")
        g = "hlslcc_zcmp" + name if cmp else name; s.samp[g] = (kind + "Shadow" * cmp, k); sw = re.search(r"\.([xyzw]+)", t); return g, n, sw[1] if sw else "xyzw"
    def ins(s, l):
        l = l.strip(); m = re.match(r"([a-z]\w*)((?:\([^)]*\))*)\s*(.*)$", l) or s.bad(l); op, _, a = m[1], m[2], split(m[3]); B = s.body.append
        if op.startswith("dcl_"): return s.dcl(op, l, a)
        sat = op.endswith("_sat"); op = op[:-4] if sat else op; op = op.replace("_indexable", "")
        if op in FLT1:
            _, sel = s.dst(a[0]); raw = op == "mov" and not sat and not re.match(r"[-|]", a[1])
            return s.put(a[0], s.src(a[1], "u", sel), "u") if raw else s.put(a[0], FLT1[op].format(*[s.src(x, "f", sel) for x in a[1:]]), "f", sat)
        if op in ("dp2", "dp3", "dp4"):
            q = range(int(op[2])); return s.put(a[0], f"dot({s.src(a[1], 'f', q)}, {s.src(a[2], 'f', q)})", "f", sat, 1)
        if op in CMP:
            t, f, y = CMP[op]; _, sel = s.dst(a[0]); x, z = (s.src(q, t, sel) for q in a[1:3])
            return s.put(a[0], f"({x} {y} {z} ? 0xffffffffu : 0u)" if len(sel) == 1 else f"(uvec{len(sel)}({f}({x}, {z})) * 0xffffffffu)", "u")
        if op in INT: t, f = INT[op]; _, sel = s.dst(a[0]); return s.put(a[0], f.format(*[s.src(x, t, sel) for x in a[1:]]), t)
        if op == "imul": _, sel = s.dst(a[1]); a[0] == "null" or s.bad("imul high"); return s.put(a[1], f"({s.src(a[2], 'i', sel)} * {s.src(a[3], 'i', sel)})", "i")
        if op == "movc":
            _, sel = s.dst(a[0]); n = len(sel); p, x, z = s.src(a[1], "u", sel), s.src(a[2], "u" if a[2][0] not in "-|" else "f", sel), s.src(a[3], "u" if a[3][0] not in "-|" else "f", sel)
            x, z = (f"floatBitsToUint({e})" if q[0] in "-|" and not q.startswith("-l(") else e for e, q in ((x, a[2]), (z, a[3])))
            e = f"({p} != 0u ? {x} : {z})" if n == 1 else f"{ty('u', n)}(" + ", ".join(f"({p}).{C[i]} != 0u ? ({x}).{C[i]} : ({z}).{C[i]}" for i in range(n)) + ")"
            return s.put(a[0], f"clamp(uintBitsToFloat({e}), 0.0, 1.0)", "f") if sat else s.put(a[0], e, "u")
        if op in ("ftoi", "ftou", "itof", "utof"):
            _, sel = s.dst(a[0]); n = len(sel); f, t = {"ftoi": "fi", "ftou": "fu", "itof": "if", "utof": "uf"}[op]; return s.put(a[0], f"{ty(t, n)}({s.src(a[1], f, sel)})", t)
        if op == "sincos":
            tmp = "sc" + str(len(s.body)); _, sel = s.dst(next(x for x in a[:2] if x != "null")); B(f"{ty('f', len(sel))} {tmp} = {s.src(a[2], 'f', sel)};")
            [s.put(d, f"{f}({tmp})", "f", sat) for d, f in ((a[0], "sin"), (a[1], "cos")) if d != "null"]; return
        if op.startswith("sample") and op != "sampleinfo_uint":
            c = op in ("sample_c", "sample_c_lz"); g, n, sw = s.tx(a[2], c); uv = s.src(a[1], "f", range(n)); _, sel = s.dst(a[0]); w = "".join(sw[i] for i in sel)
            if c:
                e = f"vec{n + 1}({uv}, {s.src(a[4], 'f', [0])})"; return s.put(a[0], f"textureLod({g}, {e}, 0.0)" if op.endswith("_lz") and s.samp[g][0] == "sampler2DShadow" else f"texture({g}, {e})", "f", sat, 1)
            e = {"sample": f"texture({g}, {uv})", "sample_l": f"textureLod({g}, {uv}, X)", "sample_b": f"texture({g}, {uv}, X)", "sample_d": f"textureGrad({g}, {uv}, X, Y)"}.get(op) or s.bad(op)
            if op in ("sample_l", "sample_b"): e = e.replace("X", s.src(a[4], "f", [0]))
            if op == "sample_d": e = e.replace("X", s.src(a[4], "f", range(n))).replace("Y", s.src(a[5], "f", range(n)))
            return s.put(a[0], f"{e}.{w}", "f", sat)
        if op in ("ld", "ldms"):
            g, n, sw = s.tx(a[2]); _, sel = s.dst(a[0]); w = "".join(sw[i] for i in sel); return s.put(a[0], f"texelFetch({g}, {s.src(a[1], 'i', range(n))}, {s.src(a[3], 'i', [0]) if op == 'ldms' else s.src(a[1], 'i', [3])}).{w}", "f")
        if op in ("if_nz", "if_z"): return B(f"if ({s.src(a[0], 'u', [0])} {'!=' if op == 'if_nz' else '=='} 0u) {{")
        if op in ("breakc_nz", "breakc_z"): return B(f"if ({s.src(a[0], 'u', [0])} {'!=' if op.endswith('nz') else '=='} 0u) break;")
        if op in ("discard_nz", "discard_z"): return B(f"if ({s.src(a[0], 'u', [0])} {'!=' if op.endswith('nz') else '=='} 0u) discard;")
        if op == "switch": return B(f"switch ({s.src(a[0], 'i', [0])}) {{")
        if op == "case": return B(f"case {s.src(a[0], 'i', [0])}:")
        one = {"else": "} else {", "endif": "}", "loop": "while (true) {", "endloop": "}", "endswitch": "}", "break": "break;", "continue": "continue;", "default": "default:", "ret": "RETURN"}.get(op) or s.bad("instruction " + l)
        B(one)
    def dcl(s, op, l, a):
        if op == "dcl_temps": s.temps = int(a[0])
        elif op == "dcl_indexableTemp": m = re.match(r"dcl_indexableTemp x(\d+)\[(\d+)\]", l); s.decl.append(f"uvec4 x{m[1]}[{m[2]}];")
        elif op == "dcl_immediateConstantBuffer":
            v = [[icbv(x.strip()) for x in q.split(",")] for q in re.findall(r"\{([^{}]+)\}", l)]; s.icb = "const uvec4 icb[%d] = uvec4[%d](%s);" % (len(v), len(v), ", ".join(f"uvec4({', '.join(q)})" for q in v))
        elif op.startswith("dcl_resource"):
            m = re.match(r"dcl_resource_(\w+).*\bt(\d+)", l); s.res[int(m[2])] = m[1]
        elif op == "dcl_sampler" or op.startswith(("dcl_constantbuffer", "dcl_globalFlags")): pass
        elif op.startswith("dcl_output"):
            m = re.search(r"\bo(\d+)", l); s.idx.setdefault("o", set()).add(m[1]) if m else None
        elif op.startswith("dcl_input"):
            m = re.search(r"\bv(\d+)", l); s.idx.setdefault("v", set()).add(m[1]) if m else s.bad(l)
            if m:
                q = re.search(r"\bv\d+\.([xyzw]+)", l); s.used.setdefault(m[1], set()).update(q[1] if q else "xyzw")
                if "noperspective" in l or "constant" in l: s.used.setdefault("flat" + m[1], l)
        else: s.bad(l)
    def run(s):
        if s.stage not in ("vs", "ps"): s.bad("stage " + s.stage)
        ints = set(); FL = set(FLT1) | {"dp2", "dp3", "dp4", "sincos", "itof", "utof"}
        for l in s.code[1:]:
            q = l.strip().split(" ", 1); op = q[0].replace("_sat", "").split("(")[0]
            if op.startswith("dcl_") or len(q) < 2: continue
            fl = op in FL and op != "mov" or op.startswith(("sample", "ld"))
            if not fl and op != "mov" and op != "movc":
                ints |= set(re.findall(r"\b([rvo]\d+)\b", q[1])) if op not in CMP and op not in ("ftoi", "ftou", "discard_nz", "discard_z", "if_nz", "if_z", "breakc_nz", "breakc_z") else set(re.findall(r"\b([ro]\d+)\b", split(q[1])[0]))
            elif op == "movc": ints |= set(re.findall(r"\b([rv]\d+)\b", split(q[1])[1]))
            ints |= set(re.findall(r"\[(r\d+)\.", q[1])); 
            if op in ("itof", "utof"): ints |= set(re.findall(r"\b([rv]\d+)\b", split(q[1])[1]))
        s.flt = {f"{k}{i}" for k in "rvo" for i in range(64)} - ints - {f"{'v' if k == 0 else 'o'}{x[3]}" for k, S in enumerate((s.sin, s.sout)) for x in S if x[5] != "float" or x[4] in ("FFACE", "VERTID", "INSTID")}
        icb = None; it = iter(s.code[1:])
        for l in it:
            if "dcl_immediateConstantBuffer" in l:
                while l.count("{") > l.count("}"): l += next(it)
            s.ins(l)
        vs = s.stage == "vs"; io, pre, post = [], [], []; W = {"float": "f", "int": "i", "uint": "u"}
        for name, i, mask, reg, sysv, fmt in s.sin:
            if not reg.isdigit(): s.bad("input " + name)
            n = len(mask); t = W[fmt]
            if reg not in s.idx.get("v", ()) or not s.used[reg] & set(mask): 
                continue
            if sysv == "NONE" or vs and sysv not in ("VERTID", "INSTID"):
                g = f"in_{name}{i}" if vs else f"vs_{name}{i}"; io.append(f"{'flat ' * (t != 'f' or not vs and 'constant' in s.used.get('flat' + reg, ''))}in {'highp ' * (not vs)}{ty(t, n)} {g};"); w = n
            else: g, t = {"POS": ("vec4(gl_FragCoord.xyz, 1.0 / gl_FragCoord.w)", "f"), "FFACE": ("(gl_FrontFacing ? 0xffffffffu : 0u)", "u"), "VERTID": ("uint(gl_VertexID)", "u"), "INSTID": ("uint(gl_InstanceID)", "u")}.get(sysv) or s.bad("system value " + sysv); g = f"{g}.{mask}" if sysv == "POS" else g
            pre.append(f"v{reg}.{mask} = {g if 'v' + reg in s.flt else s.cast2u(g, t, n)};")
        for name, i, mask, reg, sysv, fmt in s.sout:
            if name == "SV_DEPTH": continue
            n = len(mask); t = W[fmt]
            if vs and sysv == "POS": post.append(f"gl_Position = {s.reg('o' + reg, 'xyzw', 4, 'f')};"); continue
            if vs and sysv != "NONE": s.bad("output " + sysv)
            g = f"vs_{name}{i}" if vs else f"SV_Target{i}"; io.append((f"{'flat ' * (t != 'f')}out highp " if vs else f"layout(location = {i}) out highp ") + f"{ty(t, n)} {g};"); post.append(f"{g} = {s.reg('o' + reg, mask, n, t)};")
        un = [f"uniform {ty(k, d)} {n}{f'[{c}]' * bool(c)};" for n, (k, d, c) in s.uni.items()] + [f"UNITY_LOCATION({u}) uniform highp {k} {n};" for n, (k, u) in s.samp.items()]
        regs = [f"vec4 {k} = vec4(0.0);" if k in s.flt else f"uvec4 {k} = uvec4(0u);" for k in [f"r{i}" for i in range(s.temps)] + [k + i for k in "vo" for i in sorted(s.idx.get(k, ()), key=int)]] + s.decl
        # early returns: the last one falls through, others leave a helper
        body = s.body[:-1] if s.body and s.body[-1] == "RETURN" else s.body; ret = "{ " + " ".join(post) + " return; }"; d = 1; out = []
        for b in body:
            d -= b.startswith("}"); out.append("    " * d + b.replace("RETURN", ret)); d += b.endswith("{")
        if s.icb: un.append(s.icb)
        return "\n".join(io + un + ["void main() {"] + ["    " + x for x in regs + pre] + out + ["    " + x for x in post] + ["}"])
    def cast2u(s, g, t, n): return {"f": f"floatBitsToUint({g})", "i": f"{ty('u', n)}({g})", "u": g}[t]
