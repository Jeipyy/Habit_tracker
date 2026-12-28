"""Punto de entrada local. No conecta ni migra al importar."""

from habital.factory import create_app

__all__ = ["create_app"]

if __name__ == "__main__":
    from scripts.demo import run

    run("dev")
