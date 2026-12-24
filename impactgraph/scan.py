"""Build a starter dependency manifest from Python source imports without executing it."""
import argparse
import ast
import json
from pathlib import Path
from .engine import MAX_NODES

SKIP={".git",".venv","venv","node_modules","__pycache__","dist","build"}

def scan(root):
    root=Path(root).resolve()
    # Bound traversal, exclude symlinks (including directory symlinks), and do not execute modules.
    import os
    files=[]
    for folder, dirs, names in os.walk(root,followlinks=False):
        dirs[:]=sorted(d for d in dirs if d not in SKIP and not d.startswith(".") and not (Path(folder)/d).is_symlink())
        for name in sorted(names):
            path=Path(folder)/name
            if name.endswith(".py") and not path.is_symlink() and path.is_file() and path.stat().st_size<=250_000:
                files.append(path)
                if len(files)>MAX_NODES:
                    raise ValueError(f"Scan exceeds {MAX_NODES} Python files. Choose a smaller source directory.")
    modules={}
    for p in files:
        rel=p.relative_to(root)
        mod=".".join(rel.with_suffix("").parts)
        if mod.endswith(".__init__"):mod=mod[:-9]
        modules[mod]=rel.as_posix()
    edges=set()
    warnings=[]
    for module,rel in modules.items():
        try:
            tree=ast.parse((root/rel).read_bytes(),filename=rel)
        except (SyntaxError,ValueError,OSError) as e:
            warnings.append(f"{rel}: could not parse ({type(e).__name__})")
            continue
        package=module if rel.endswith("/__init__.py") else module.rpartition(".")[0]
        for n in ast.walk(tree):
            targets=[]
            if isinstance(n,ast.Import):
                targets=[a.name for a in n.names]
            elif isinstance(n,ast.ImportFrom):
                if n.level:
                    parts=package.split(".") if package else []
                    if n.level>len(parts):continue
                    base=".".join(parts[:len(parts)-n.level+1]+([n.module] if n.module else []))
                else:base=n.module or ""
                targets=[base+"."+a.name if base else a.name for a in n.names]+[base]
            for target in targets:
                # A package or module may be directly imported; progressively match its parents.
                while target:
                    if target in modules:
                        if modules[target]!=rel:edges.add((rel,modules[target]))
                        break
                    target=target.rpartition(".")[0]
    if not files:raise ValueError("No eligible Python files found.")
    return {"nodes":[{"id":rel,"label":Path(rel).stem,"kind":"module","criticality":2,"paths":[rel]} for rel in sorted(modules.values())],
            "edges":[{"source":s,"target":t} for s,t in sorted(edges)],"scan_warnings":warnings}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("root",nargs="?",default=".")
    args=p.parse_args()
    try:print(json.dumps(scan(args.root),indent=2))
    except ValueError as e:p.error(str(e))
if __name__=="__main__":main()
