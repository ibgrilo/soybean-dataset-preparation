# Soybean Dataset Preparation

Preparação de um subconjunto balanceado da **Auburn Soybean Disease Image Dataset (ASDID)** para experimentos de processamento digital de imagens e classificação de doenças foliares da soja.

## Base de dados

Fonte original: [ASDID — Dryad](https://doi.org/10.5061/dryad.41ns1rnj3).

Base preparada: [Google Drive](INSERIR_LINK).

| Arquivo original | Classe | Imagens disponíveis |
|---|---|---:|
| `healthy.zip` | Saudável | 1.632 |
| `soybean_rust.zip` | Ferrugem asiática | 1.627 |
| `target_spot.zip` | Mancha-alvo | 1.081 |
| **Total** | | **4.340** |

Para reproduzir a preparação, baixe os três arquivos ZIP e coloque-os na pasta `raw/`, sem extraí-los.

## Configuração

Requisitos: Python 3.11 ou superior (recomendado). Não é necessário utilizar GPU.

```bash
python -m venv .venv
```

Ativação no Windows:

```powershell
.\.venv\Scripts\Activate.ps1
```

Ativação no Linux/macOS:

```bash
source .venv/bin/activate
```

Instalação das dependências:

```bash
pip install -r requirements.txt
```

## Metodologia

1. Análise automática das condições de fundo das 4.340 imagens.
2. Curadoria manual, priorizando folíolos individuais sobre fundos controlados.
3. Balanceamento das classes com semente aleatória 42.
4. Correção da orientação EXIF e conversão para RGB de 8 bits por canal.
5. Redimensionamento proporcional para até 512 pixels no maior lado, utilizando `INTER_AREA`, sem ampliação ou preenchimento artificial.
6. Verificação de duplicatas exatas por SHA-256.
7. Exportação em PNG e geração de metadados.

Não são aplicados filtros, realces, segmentação ou remoção de fundo durante a preparação.

## Reprodução

Para reproduzir a base final utilizando a seleção manual já disponibilizada no repositório:

```bash
python scripts/prepare_dataset.py --selection selection.csv
```

Para repetir a análise de fundo e a curadoria:

```bash
python scripts/analyze_backgrounds.py
python scripts/curate_dataset.py
```

A ferramenta de curadoria gera uma interface HTML em `background_analysis/curation.html`, permitindo revisar as imagens e exportar uma nova seleção.

### Estrutura da saída

```text
dataset_controlled/
├── saudavel/
├── ferrugem_asiatica/
├── mancha_alvo/
├── metadata.csv
└── statistics.json
```

O `selection.csv` registra as imagens aprovadas na curadoria. O `metadata.csv` contém informações de origem, dimensões, tamanhos e hashes das imagens selecionadas, enquanto o `statistics.json` registra os parâmetros e resultados da execução.

## Resultados

| Classe | Disponíveis | Aprovadas | Selecionadas | Tamanho final |
|---|---:|---:|---:|---:|
| Saudável | 1.632 | 279 | 200 | 44,65 MB |
| Ferrugem asiática | 1.627 | 200 | 200 | 60,19 MB |
| Mancha-alvo | 1.081 | 344 | 200 | 48,99 MB |
| **Total** | **4.340** | **823** | **600** | **153,83 MB** |

| Indicador | Resultado |
|---|---:|
| Tamanho dos ZIPs originais | 19,73 GB |
| Imagens selecionadas antes do redimensionamento | 1,98 GB |
| Base final | 153,83 MB |
| Redução por redimensionamento e conversão | 92,24% |
| Redução total, incluindo a seleção | 99,22% |
| Imagens inválidas entre as examinadas | 0 |
| Duplicatas exatas detectadas | 0 |

A base é destinada aos experimentos realizados no Google Colab, onde são executados o pré-processamento, a restauração, a segmentação e a classificação.

A divisão estratificada de 70/15/15 corresponde a 420 imagens de treino, 90 de validação e 90 de teste. Essa divisão é realizada pelo notebook, não pelos scripts deste repositório. Imagens relacionadas devem permanecer no mesmo conjunto sempre que identificáveis.

Este projeto prepara um subconjunto derivado da ASDID. Consulte o repositório original para informações de autoria, citação e condições de reutilização.