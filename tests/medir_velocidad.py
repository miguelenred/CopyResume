#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# CopyResume (medir la velocidad real) - http://miguelenred.es/copyresume
# Licencia / License: Apache 2.0 (ver / see LICENSE).
"""Mide la velocidad real de CopyResume (y, si se indica, de otro script de
copia) copiando el MISMO archivo al MISMO destino.

Cada pasada copia a una subcarpeta nueva DESTINO/_medicion_xxxx/ que se borra
al terminar: no toca nada mas del destino.

Uso / usage:
    python tests/medir_velocidad.py ORIGEN DESTINO [--viejo SCRIPT] [--hilos 4,8] [--pasadas 2]

Ejemplo / example:
    python tests\\medir_velocidad.py D:\\imagen.iso \\\\NAS\\pruebas --viejo C:\\scripts\\copiar_reanudable.py
"""
import argparse
import os
import shutil
import subprocess
import sys
import time
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
NEW = os.path.join(os.path.dirname(HERE), "CopyResume.py")


def size_of(path):
    if os.path.isfile(path):
        return os.path.getsize(path)
    return sum(os.path.getsize(os.path.join(r, f))
               for r, _d, fs in os.walk(path) for f in fs)


def main():
    ap = argparse.ArgumentParser(description="Mide la velocidad real de copia")
    ap.add_argument("origen", help="archivo o carpeta a copiar")
    ap.add_argument("destino", help="carpeta de destino (se usa una subcarpeta temporal)")
    ap.add_argument("--viejo", help="otro script de copia para comparar (mismos argumentos)")
    ap.add_argument("--hilos", default="4,8",
                    help="valores de --threads a probar en CopyResume (por defecto 4,8)")
    ap.add_argument("--pasadas", type=int, default=2, help="pasadas de cada variante (2)")
    args = ap.parse_args()

    total = size_of(args.origen)
    if total <= 0:
        sys.exit("el origen esta vacio")
    variants = []
    if args.viejo:
        variants.append(("script viejo", [args.viejo]))
    variants.append(("CopyResume automatico", [NEW, "--lines"]))
    for h in [x.strip() for x in args.hilos.split(",") if x.strip()]:
        variants.append((f"CopyResume --threads {h}", [NEW, "--lines", "--threads", h]))

    base = os.path.join(args.destino, f"_medicion_{uuid.uuid4().hex[:8]}")
    os.makedirs(base)
    print(f"Origen: {args.origen} ({total / 1048576:.1f} MB)")
    print(f"Destino de prueba: {base} (se borra al terminar)\n")
    results = {name: [] for name, _c in variants}
    try:
        for p in range(args.pasadas):
            order = variants if p % 2 == 0 else list(reversed(variants))
            for name, cmd in order:
                dst = os.path.join(base, f"v{abs(hash(name)) % 10000}_{p}")
                os.makedirs(dst)
                script, extra = cmd[0], cmd[1:]
                t0 = time.perf_counter()
                r = subprocess.run([sys.executable, script, args.origen, dst] + extra,
                                   capture_output=True, text=True)
                el = time.perf_counter() - t0
                ok = r.returncode == 0 and size_of(dst) >= total
                speed = total / 1048576 / el
                results[name].append(speed if ok else 0.0)
                print(f"  pasada {p + 1}: {name:28} {speed:7.1f} MB/s"
                      + ("" if ok else f"   (FALLO: codigo {r.returncode})"))
                shutil.rmtree(dst, ignore_errors=True)
    finally:
        shutil.rmtree(base, ignore_errors=True)
    print("\nResultado (mejor pasada de cada uno):")
    for name, v in results.items():
        print(f"  {name:28} {max(v):7.1f} MB/s")


if __name__ == "__main__":
    main()
