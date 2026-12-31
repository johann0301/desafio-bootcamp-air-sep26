from io import BytesIO

import pandas as pd
import pyarrow as pa


def lambda_handler(event, context):
    dados = pd.DataFrame([
        {"doc_id": "TESTE-01", "secao": "Férias", "status": "vigente"},
        {"doc_id": "TESTE-02", "secao": "Revisão", "status": "revogada"},
    ])

    parquet = dados.to_parquet(engine="pyarrow", index=False)
    leitura = pd.read_parquet(BytesIO(parquet), engine="pyarrow")
    pd.testing.assert_frame_equal(dados, leitura)

    return {
        "resultado": "dados iguais",
        "linhas": len(leitura),
        "bytes_parquet": len(parquet),
        "pandas": pd.__version__,
        "pyarrow": pa.__version__,
    }
