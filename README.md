# Soybean Dataset Preparation

Preparação de um subconjunto balanceado da **Auburn Soybean Disease Image Dataset (ASDID)** para experimentos de processamento digital de imagens e classificação de doenças foliares da soja. O script trabalha diretamente com os arquivos ZIP originais, sem precisar extraí-los integralmente.

## 1. Obtenção da base original

Acesse o repositório [Dryad — Auburn Soybean Disease Image Dataset](https://doi.org/10.5061/dryad.41ns1rnj3) e baixe individualmente os três arquivos abaixo. Não é necessário baixar as demais classes nem os arquivos `unused_*`.

| Arquivo | Classe de saída | Imagens disponíveis | Tamanho aproximado |
|---|---|---:|---:|
| `healthy.zip` | `saudavel` | 1.632 | 7,10 GB |
| `soybean_rust.zip` | `ferrugem_asiatica` | 1.627 | 8,38 GB |
| `target_spot.zip` | `mancha_alvo` | 1.081 | 4,25 GB |
| **Total** | | **4.340** | **19,73 GB** |

Os números correspondem aos arquivos utilizados neste projeto. Baixe também o README original da base, se desejar consultar sua documentação e condições de uso. Mantenha os ZIPs intactos, com seus nomes originais, na pasta `raw/`. As pastas internas dos ZIPs não precisam ser alteradas.

## 2. Estrutura do projeto

```text
soybean-dataset-preparation/
├── raw/
│   ├── healthy.zip
│   ├── soybean_rust.zip
│   └── target_spot.zip
├── scripts/
│   └── prepare_dataset.py
├── dataset/                 # Gerada pelo script; deve estar vazia antes da execução
├── .gitignore
├── requirements.txt
└── README.md
```

## 3. Configuração do ambiente

Requisitos: Python 3 (recomenda-se 3.11 ou 3.12), conexão para baixar os arquivos e espaço em disco para os ZIPs e a saída. O processamento utiliza CPU; não exige GPU.

Abra o terminal na raiz do projeto.

### Windows (PowerShell)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Caso o PowerShell bloqueie a ativação do ambiente, é possível usar diretamente `.\.venv\Scripts\python.exe -m pip install -r requirements.txt` e executar o script com o mesmo interpretador, sem alterar a política de execução.

### Linux ou macOS

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

## 4. Execução

Para reproduzir a configuração utilizada no trabalho:

```bash
python scripts/prepare_dataset.py --count 500 --size 512 --seed 42 --workers 4
```

Os mesmos valores são os padrões do script, portanto também é possível executar apenas `python scripts/prepare_dataset.py`.

| Argumento | Padrão | Descrição |
|---|---:|---|
| `--count` | 500 | Número de imagens por classe |
| `--size` | 512 | Comprimento máximo do maior lado, em pixels |
| `--seed` | 42 | Semente da seleção aleatória |
| `--workers` | 4 | Número de threads de processamento |

Para um teste rápido, use `python scripts/prepare_dataset.py --count 10`. Antes de executar novamente, mova ou renomeie a pasta `dataset/` gerada pelo teste. O script recusa sobrescrever uma pasta de saída não vazia. Use `--help` para consultar as opções.

## 5. Metodologia de preparação

1. Listagem e ordenação dos arquivos de imagem nos ZIPs.
2. Embaralhamento reproduzível usando a semente 42 e seleção de 500 imagens válidas por classe.
3. Decodificação, correção da orientação EXIF e conversão para RGB de 8 bits por canal.
4. Redimensionamento proporcional com `cv2.INTER_AREA`, limitando o maior lado a 512 pixels, sem ampliar imagens menores e sem inserir bordas artificiais.
5. Verificação de duplicatas exatas por SHA-256 dos arquivos originais e dos pixels redimensionados, inclusive entre classes.
6. Exportação em PNG (compressão sem perdas dos pixels já redimensionados), com nomes padronizados e geração de metadados.

O redimensionamento reduz a informação espacial da imagem; o uso de PNG não recupera detalhes perdidos nessa etapa ou na compressão original. Não são aplicadas correção gama, CLAHE, segmentação, equalização, remoção de fundo ou outras transformações experimentais. Essas etapas permanecem sob responsabilidade do notebook de análise.

## 6. Saída gerada

```text
dataset/
├── saudavel/                  # 500 PNGs
├── ferrugem_asiatica/         # 500 PNGs
├── mancha_alvo/               # 500 PNGs
├── metadata.csv
└── statistics.json
```

- `metadata.csv`: classe, ZIP e caminho original, nome de saída, dimensões antes e depois, tamanhos em bytes e hashes SHA-256 de cada imagem selecionada.
- `statistics.json`: parâmetros da execução, quantidade de imagens disponíveis, examinadas e selecionadas, descartes, tamanhos e percentuais de redução.

## 7. Resultado da execução de referência

| Classe | Disponíveis | Selecionadas | Tamanho final |
|---|---:|---:|---:|
| Saudável | 1.632 | 500 | 143,34 MB |
| Ferrugem asiática | 1.627 | 500 | 156,62 MB |
| Mancha-alvo | 1.081 | 500 | 145,94 MB |
| **Total** | **4.340** | **1.500** | **445,90 MB** |

| Indicador | Resultado |
|---|---:|
| Tamanho dos três ZIPs | 19,73 GB |
| Tamanho das imagens selecionadas antes da redução | 6,71 GB |
| Tamanho dos PNGs gerados | 445,90 MB |
| Redução de armazenamento das imagens selecionadas | 93,35% |
| Redução em relação aos ZIPs completos (inclui amostragem) | 97,74% |
| Imagens inválidas entre as examinadas | 0 |
| Duplicatas exatas entre as examinadas | 0 |

Valores em unidades decimais (1 MB = 1.000.000 bytes). Os resultados acima foram registrados na execução original informada pela equipe. A verificação por hashes não identifica necessariamente fotografias distintas da mesma planta ou imagens quase idênticas. A preservação visual das lesões, especialmente as pequenas pústulas da ferrugem, deve ser validada antes do uso definitivo.

## 8. Utilização no Google Colab

Envie as três pastas de classes de `dataset/` para o diretório `dados/` esperado pelo notebook existente. Preserve os nomes `saudavel`, `ferrugem_asiatica` e `mancha_alvo`. Guarde o CSV e o JSON junto à documentação do projeto.

Atualize a identificação da fonte para ASDID/Dryad (DOI `10.5061/dryad.41ns1rnj3`) e, se necessário, o caminho da base no Drive. O notebook continua responsável pela padronização quadrada de 512 × 512 com preenchimento quando necessário, pela divisão em treino, validação e teste e pelos demais experimentos. Valide a máscara da folha com as novas imagens antes de reutilizar os parâmetros anteriores.

Uma divisão estratificada de 70/15/15 corresponde, sem restrições de agrupamento, a 350/75/75 imagens por classe (1.050/225/225 no total). A divisão não é realizada por este script. Quando houver identificação de plantas ou sessões de captura, mantenha imagens relacionadas no mesmo conjunto para reduzir o risco de vazamento de dados.

## 9. Reprodutibilidade e referência

Utilize os mesmos ZIPs, a mesma versão do script, os mesmos parâmetros e, idealmente, as mesmas versões de Python e bibliotecas. O `metadata.csv` permite conferir os arquivos selecionados e seus hashes. Diferenças de versões de bibliotecas podem alterar pixels ou tamanhos dos PNGs. As dependências em `requirements.txt` não estão fixadas porque as versões da execução original não foram informadas. Para registrar o ambiente efetivamente utilizado, execute `python -m pip freeze > requirements-lock.txt` no ambiente virtual original e preserve também a versão do Python (`python --version`).

Fonte: [Auburn Soybean Disease Image Dataset (ASDID), Dryad](https://doi.org/10.5061/dryad.41ns1rnj3). Consulte a opção de citação do repositório para obter a referência bibliográfica completa e as condições de reutilização. Este projeto prepara um subconjunto derivado; não é o produtor da base original.
