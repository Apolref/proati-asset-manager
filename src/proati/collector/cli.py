"""CLI entrypoint for local equipment diagnostics collection."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import httpx

from proati.collector.hardware import collect_system_metrics


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="proati-collect",
        description="Coleta diagnóstico local de hardware/SO/rede e envia para a API PROATI.",
    )
    parser.add_argument(
        "--asset-tag",
        required=True,
        help="Identificador patrimonial do equipamento (ex.: 17T, NB-01).",
    )
    parser.add_argument(
        "--type",
        dest="equipment_type",
        default="Notebook",
        help="Tipo do equipamento (padrão: Notebook).",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Caminho opcional para salvar o payload coletado em JSON.",
    )
    parser.add_argument(
        "--api-url",
        default=None,
        help="URL base da API PROATI para envio automático (ex.: http://localhost:8000).",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=10.0,
        help="Timeout em segundos para envio HTTP (padrão: 10.0).",
    )
    return parser


def send_to_api(payload: dict, api_url: str, timeout: float = 10.0) -> dict:
    endpoint = f"{api_url.rstrip('/')}/api/v1/equipments/collect"
    response = httpx.post(endpoint, json=payload, timeout=timeout)
    response.raise_for_status()
    return response.json()


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        payload = collect_system_metrics(
            asset_tag=args.asset_tag,
            equipment_type=args.equipment_type,
        )
    except ValueError as exc:
        print(f"[ERRO] Parâmetro inválido: {exc}", file=sys.stderr)
        return 1

    if args.output is not None:
        try:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(
                json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
                encoding="utf-8",
            )
            print(f"[OK] Diagnóstico salvo em: {args.output}")
        except OSError as exc:
            print(f"[ERRO] Falha ao salvar arquivo '{args.output}': {exc}", file=sys.stderr)
            return 1

    if args.api_url:
        try:
            result = send_to_api(payload, api_url=args.api_url, timeout=args.timeout)
            alerts = result.get("health_alerts") or []
            print(f"[OK] Equipamento {result.get('asset_tag')} sincronizado com {args.api_url}.")
            if alerts:
                print(f"[ALERTAS] {', '.join(alerts)}")
            return 0
        except httpx.HTTPError as exc:
            print(f"[ERRO] Falha ao enviar diagnóstico para {args.api_url}: {exc}", file=sys.stderr)
            return 1

    if args.output is None:
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
