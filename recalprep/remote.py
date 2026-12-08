"""Acces a la Recalbox : par le reseau (SMB, sans passer par le systeme) ou par un dossier
(partage deja monte, carte SD lue sur l'ordinateur).

Tous les chemins sont relatifs a la racine du partage "share" et utilisent "/".
"""
import os
import posixpath
import shutil
from dataclasses import dataclass
from typing import Callable, List, Optional

CHUNK = 1024 * 1024


@dataclass
class Entry:
    name: str
    is_dir: bool
    size: int


class RemoteError(Exception):
    pass


class Backend:
    label = ""

    # --- a implementer ---
    def listdir(self, rel: str) -> List[Entry]: raise NotImplementedError
    def exists(self, rel: str) -> bool: raise NotImplementedError
    def isdir(self, rel: str) -> bool: raise NotImplementedError
    def size(self, rel: str) -> int: raise NotImplementedError
    def read_bytes(self, rel: str) -> bytes: raise NotImplementedError
    def _write_bytes(self, rel: str, data: bytes): raise NotImplementedError
    def _open_write(self, rel: str): raise NotImplementedError
    def _replace(self, src: str, dst: str): raise NotImplementedError
    def makedirs(self, rel: str): raise NotImplementedError
    def remove(self, rel: str): raise NotImplementedError
    def space(self):
        """(libre, total) en octets, ou (None, None) si inconnu."""
        raise NotImplementedError

    # --- commun ---
    def read_text(self, rel: str) -> str:
        return self.read_bytes(rel).decode("utf-8", errors="replace")

    def write_text_safe(self, rel: str, text: str):
        """Ecriture sans risque de perte :
        1. ecrit un fichier temporaire et le relit ;
        2. remplace l'original par le temporaire (sans jamais supprimer l'original d'abord) ;
        3. si le serveur refuse ce remplacement, reecrit l'original a partir du contenu verifie,
           et ne supprime le temporaire qu'une fois l'original relu et correct.
        En cas d'echec, le temporaire reste sur la Recalbox comme copie de secours."""
        data = text.encode("utf-8")
        parent, leaf = posixpath.split(rel)
        tmp = posixpath.join(parent, "tmp-recalprep-" + leaf.lstrip("."))
        self._write_bytes(tmp, data)
        if self.read_bytes(tmp) != data:
            try:
                self.remove(tmp)
            except Exception:
                pass
            raise RemoteError("ecriture incomplete (carte pleine ?) : l'original n'a pas ete touche")
        try:
            self._replace(tmp, rel)
        except Exception:
            self._write_bytes(rel, data)
        if not self.exists(rel) or self.read_bytes(rel) != data:
            raise RemoteError(f"verification de {rel} echouee ; copie de secours gardee : {tmp}")
        if self.exists(tmp):
            try:
                self.remove(tmp)
            except Exception:
                pass

    def upload(self, local: str, rel: str, progress: Optional[Callable[[int], None]] = None) -> bool:
        """Copie un fichier ou un dossier du PC vers la Recalbox. Verifie les tailles ;
        retire la copie si elle est incomplete. Renvoie True si tout est bon."""
        if os.path.isdir(local):
            self.makedirs(rel)
            ok = True
            for name in sorted(os.listdir(local)):
                ok = self.upload(os.path.join(local, name), posixpath.join(rel, name), progress) and ok
            return ok
        expected = os.path.getsize(local)
        try:
            self.makedirs(posixpath.dirname(rel))
            with open(local, "rb") as src, self._open_write(rel) as dst:
                while True:
                    buf = src.read(CHUNK)
                    if not buf:
                        break
                    dst.write(buf)
                    if progress:
                        progress(len(buf))
            if self.size(rel) == expected:
                return True
        except Exception:
            pass
        try:
            if self.exists(rel):
                self.remove(rel)
        except Exception:
            pass
        return False


class LocalBackend(Backend):
    """Partage deja accessible comme dossier (lecteur reseau, montage, carte SD)."""

    def __init__(self, root: str):
        self.root = root
        self.label = root
        if not os.path.isdir(root):
            raise RemoteError(f"dossier introuvable : {root}")

    def _p(self, rel: str) -> str:
        return os.path.join(self.root, *[p for p in rel.split("/") if p])

    def listdir(self, rel):
        p = self._p(rel)
        if not os.path.isdir(p):
            return []
        out = []
        for e in os.scandir(p):
            try:
                out.append(Entry(e.name, e.is_dir(), 0 if e.is_dir() else e.stat().st_size))
            except OSError:
                pass
        return out

    def exists(self, rel): return os.path.exists(self._p(rel))
    def isdir(self, rel): return os.path.isdir(self._p(rel))
    def size(self, rel): return os.path.getsize(self._p(rel))

    def read_bytes(self, rel):
        with open(self._p(rel), "rb") as f:
            return f.read()

    def _write_bytes(self, rel, data):
        os.makedirs(os.path.dirname(self._p(rel)), exist_ok=True)
        with open(self._p(rel), "wb") as f:
            f.write(data)

    def _open_write(self, rel):
        os.makedirs(os.path.dirname(self._p(rel)), exist_ok=True)
        return open(self._p(rel), "wb")

    def _replace(self, src, dst):
        os.replace(self._p(src), self._p(dst))

    def makedirs(self, rel):
        if rel:
            os.makedirs(self._p(rel), exist_ok=True)

    def remove(self, rel):
        p = self._p(rel)
        if os.path.isdir(p):
            shutil.rmtree(p)
        elif os.path.exists(p):
            os.remove(p)

    def space(self):
        try:
            u = shutil.disk_usage(self.root)
            return u.free, u.total
        except OSError:
            return None, None


class SmbBackend(Backend):
    """Partage reseau de la Recalbox (\\\\IP\\share), parle directement le protocole SMB :
    fonctionne pareil sous Windows, macOS et Linux, sans reglage du systeme."""

    def __init__(self, host: str, share: str = "share", user: str = "", password: str = "", port: int = 445):
        try:
            import smbclient
        except ImportError as e:
            raise RemoteError("bibliotheque smbprotocol manquante (pip install smbprotocol)") from e
        self.smb = smbclient
        self.host, self.share, self.port = host, share, port
        self.label = f"\\\\{host}\\{share}"
        smbclient.ClientConfig(require_secure_negotiate=False)
        tries = [(user, password)] if user else [("guest", ""), ("root", "recalboxroot")]
        last = None
        for u, p in tries:
            try:
                smbclient.reset_connection_cache()
                smbclient.register_session(host, username=u, password=p, port=port,
                                           require_signing=False, auth_protocol="ntlm", connection_timeout=10)
                smbclient.listdir(self._p(""), port=port)
                return
            except Exception as e:  # essai suivant
                last = e
        raise RemoteError(f"connexion impossible a {self.label} : {last}")

    def _p(self, rel: str) -> str:
        parts = [p for p in rel.split("/") if p]
        return "\\\\" + "\\".join([self.host, self.share] + parts)

    def listdir(self, rel):
        out = []
        try:
            for e in self.smb.scandir(self._p(rel), port=self.port):
                try:
                    info = e.smb_info   # deja fourni par le listage (e.stat() oublierait le port)
                    is_dir = bool(info.file_attributes & 0x10)
                    out.append(Entry(e.name, is_dir, 0 if is_dir else int(info.end_of_file)))
                except Exception:
                    pass
        except Exception:
            return []
        return out

    # Certaines Recalbox refusent ponctuellement l'interrogation directe d'un fichier (stat) alors que
    # le listage du dossier marche : on se rabat alors sur le listage, pour ne jamais croire
    # a tort qu'un fichier (recalbox.conf...) est absent.
    def _entry(self, rel):
        parent, leaf = posixpath.split(rel.strip("/"))
        for e in self.listdir(parent):
            if e.name == leaf:
                return e
        return None

    def exists(self, rel):
        try:
            self.smb.stat(self._p(rel), port=self.port)
            return True
        except Exception:
            return self._entry(rel) is not None

    def isdir(self, rel):
        try:
            import stat as st
            return st.S_ISDIR(self.smb.stat(self._p(rel), port=self.port).st_mode)
        except Exception:
            e = self._entry(rel)
            return bool(e and e.is_dir)

    def size(self, rel):
        try:
            return self.smb.stat(self._p(rel), port=self.port).st_size
        except Exception:
            e = self._entry(rel)
            if e is None:
                raise
            return e.size

    def read_bytes(self, rel):
        with self.smb.open_file(self._p(rel), mode="rb", port=self.port) as f:
            return f.read()

    def _write_bytes(self, rel, data):
        with self._open_write(rel) as f:
            f.write(data)

    def _open_write(self, rel):
        # supprimer puis creer un fichier neuf : evite les soucis d'ecrasement (fichiers caches, serveurs stricts)
        if self.exists(rel):
            self.smb.remove(self._p(rel), port=self.port)
        return self.smb.open_file(self._p(rel), mode="xb", port=self.port)

    def _replace(self, src, dst):
        self.smb.replace(self._p(src), self._p(dst), port=self.port)

    def makedirs(self, rel):
        # dossier par dossier : certains serveurs repondent "acces refuse" au lieu de "chemin introuvable"
        cur = ""
        for part in [p for p in rel.split("/") if p]:
            cur = posixpath.join(cur, part)
            if not self.isdir(cur):
                try:
                    self.smb.mkdir(self._p(cur), port=self.port)
                except Exception:
                    if not self.isdir(cur):
                        raise

    def remove(self, rel):
        p = self._p(rel)
        if self.isdir(rel):
            for e in self.listdir(rel):
                self.remove(posixpath.join(rel, e.name))
            self.smb.rmdir(p, port=self.port)
        elif self.exists(rel):
            self.smb.remove(p, port=self.port)

    def space(self):
        try:
            v = self.smb.stat_volume(self._p(""), port=self.port)
            return v.caller_available_size, v.total_size
        except Exception:
            return None, None


def connect(target: str, user: str = "", password: str = "") -> Backend:
    """target = adresse IP / nom de la Recalbox, \\\\IP\\share, smb://IP/share, ou un dossier."""
    t = (target or "").strip()
    if not t:
        raise RemoteError("indique l'adresse de la Recalbox ou un dossier")
    if os.path.isdir(t):
        return LocalBackend(t)
    host, share, port = t, "share", 445
    if t.lower().startswith("smb://"):
        rest = t[6:].strip("/").split("/")
        host, share = rest[0], (rest[1] if len(rest) > 1 else "share")
    elif t.startswith("\\\\") or t.startswith("//"):
        rest = t.replace("/", "\\").strip("\\").split("\\")
        host, share = rest[0], (rest[1] if len(rest) > 1 else "share")
    if ":" in host and host.count(":") == 1:
        host, p = host.split(":")
        port = int(p)
    return SmbBackend(host, share, user, password, port)
