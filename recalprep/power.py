"""Redemarrer ou eteindre la Recalbox a distance (SSH, active par defaut sur Recalbox).
Utilise paramiko (pur Python) : fonctionne pareil sous Windows, macOS et Linux."""
import socket

ACTIONS = {
    "reboot": ("sync; (sleep 1; reboot) >/dev/null 2>&1 &", "Redemarrage"),
    "poweroff": ("sync; (sleep 1; poweroff) >/dev/null 2>&1 &", "Extinction"),
}


class PowerError(Exception):
    pass


def run(host: str, action: str, user: str = "root", password: str = "recalboxroot", port: int = 22,
        client_factory=None) -> str:
    if action not in ACTIONS:
        raise PowerError("action inconnue")
    if not host:
        raise PowerError("adresse IP de la Recalbox inconnue (connecte-toi par son adresse, pas par un dossier)")
    if client_factory is None:
        try:
            import paramiko
        except ImportError as e:
            raise PowerError("bibliotheque paramiko manquante : relance l'outil avec son lanceur pour l'installer") from e

        def client_factory():
            c = paramiko.SSHClient()
            c.set_missing_host_key_policy(paramiko.AutoAddPolicy())   # reseau local, cle propre a chaque carte
            return c
    cmd, label = ACTIONS[action]
    c = client_factory()
    try:
        c.connect(host, port=port, username=user, password=password, timeout=8, banner_timeout=8,
                  auth_timeout=8, allow_agent=False, look_for_keys=False)
    except socket.timeout:
        raise PowerError(f"la Recalbox ({host}) ne repond pas en SSH")
    except Exception as e:
        name = e.__class__.__name__
        if "Authentication" in name:
            raise PowerError("mot de passe SSH refuse (par defaut : root / recalboxroot)")
        if "NoValidConnections" in name or isinstance(e, ConnectionRefusedError):
            raise PowerError("SSH ferme sur la Recalbox : active « Acces SSH » dans l'onglet Configuration, "
                             "ou redemarre-la depuis son menu")
        raise PowerError(f"connexion SSH impossible : {e}")
    try:
        c.exec_command(cmd, timeout=5)
    finally:
        try:
            c.close()
        except Exception:
            pass
    return label
