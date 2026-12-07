r"""CopyResume: lo mismo que "python CopyResume.py ...", pero arranca antes.
Python guarda CopyResume.py ya compilado en __pycache__ (junto a el) y no lo
vuelve a compilar mientras no cambie (medido copiando una carpeta vacia:
0,28 s con CopyResume.py y 0,13 s con cr.py). Ej.: python cr.py D:\datos \\NAS\datos --sync
Same as "python CopyResume.py ...", but starts faster: Python keeps the
compiled script in __pycache__ and only recompiles it when it changes."""
import os
import sys

sys.argv[0] = os.path.join(os.path.dirname(os.path.abspath(__file__)), "CopyResume.py")
import CopyResume  # noqa: E402

CopyResume.main()
