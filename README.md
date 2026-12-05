# DHAV Forensic Carver

**Equipe:** Pedro Gabriel Carvalho Fernandes e Ian de Siqueira Vasconcelos

Ferramenta forense desenvolvida **exclusivamente com a biblioteca padrão do Python** para localizar, recortar (*carving*), catalogar em SQLite e reconstruir vídeos (via FFmpeg) a partir de uma imagem bruta de disco (`img.dd`) de gravadores DVR no formato proprietário **DHAV**.

---

## Arquitetura Modular (SOLID)

```text
UNIFOR-IA-dhav-carv/
├── main.py             # Ponto de entrada (lê ./img.dd e orquestra o pipeline)
├── src/
│   ├── schema.py       # Estruturas imutáveis (FrameHeader, DhavFrame) e tipos
│   ├── decode.py       # Decodificação bit a bit do timestamp de 32 bits
│   ├── scan.py         # Varredura mmap somente leitura e recorte nas 3 regras
│   ├── db.py           # Persistência SQLite parametrizada e checagem de hash
│   └── video.py        # Junção por câmera (.h264/.dav) e conversão via FFmpeg
└── docs/
    ├── relatorio.md    # Relatório técnico em Markdown
    └── relatorio.pdf   # Relatório técnico diagramado (8 páginas em A4)
```

| Arquivo | Responsabilidade |
| :--- | :--- |
| `main.py` | Ponto de entrada: define `IMAGE_PATH = Path("./img.dd")`, calcula SHA-256 em blocos de 1 MiB, verifica reprocessamento e orquestra o pipeline. |
| `src/schema.py` | Estruturas de dados imutáveis (`FrameHeader`, `DhavFrame`) e mapa de tipos (`FRAME_TYPE_NAMES`). |
| `src/decode.py` | Decodificação bit a bit (`>>` e `&`) do timestamp compactado de 32 bits do cabeçalho DHAV. |
| `src/scan.py` | Varredura somente leitura com `mmap(..., access=mmap.ACCESS_READ)`, leitura *little-endian* (`struct`), recorte pelas 3 regras sem depender do rodapé `dhav` e gravação por câmera com `pathlib`. |
| `src/db.py` | Inicialização do banco SQLite (`dhav_catalog.db`), checagem de hash duplicado e inserção transacional usando apenas consultas parametrizadas (`?`). |
| `src/video.py` | Junção ordenada dos frames de vídeo (`0xFD`/`0xFC`) por câmera em `.h264`/`.dav` e encapsulamento em `.mp4` via **FFmpeg**. |

---

## Como Executar

1. Coloque o arquivo `img.dd` na raiz do projeto (`./img.dd`).
2. Execute com Python 3.10+:

```bash
python main.py
```

### Saídas geradas em `output/`

```text
output/
├── dhav_catalog.db     # Banco SQLite com tabelas images e frames
├── frames/             # Pastas camera_01 .. camera_08 com os 350 frames recortados
└── videos/             # Fluxos .h264, .dav e vídeos .mp4 por câmera
```

> Na segunda execução com o mesmo `img.dd`, o SHA-256 é detectado no SQLite e a ferramenta pergunta se deseja reprocessar (`[s/N]`).

---

## Resultados da Validação (`img.dd`)

- **SHA-256:** `4704e011060d0a05104a676e99c5f4ae743314c4d9b26033de0303b38924bf6a` (`10.132.994` bytes)
- **Frames recortados:** **350 frames** (`12` I-frames `0xFD`, `326` P-frames `0xFC`, `12` metadados `0xF1`)
- **Rodapé `dhav`:** `0` com rodapé | `350` sem rodapé
- **Câmeras:** **8 câmeras** (`camera_01` a `camera_08`)
- **Intervalo temporal:** **`2017-06-16 21:55:12` -> `2017-06-16 21:55:23`**
- **Desempenho (`mmap.find` vs busca byte a byte):** `~19 ms` vs `1.888,88 ms` (**~100x mais rápido**)
- **Vídeos FFmpeg:** **8/8 MP4s** (`H.264 High`, `yuv420p`, `1280×720`) gerados e validados sem erros.

| Câmera | Canal | Total de Frames | I-frames (`0xFD`) | P-frames (`0xFC`) | Texto (`0xF1`) | Frames no MP4 | Tamanho MP4 |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| 01 | 0 | 92 | 3 | 87 | 2 | 78 | 1.079.168 B |
| 02 | 1 | 25 | 1 | 23 | 1 | 15 | 254.925 B |
| 03 | 2 | 29 | 1 | 27 | 1 | 25 | 343.097 B |
| 04 | 3 | 40 | 1 | 37 | 2 | 9 | 198.902 B |
| 05 | 4 | 43 | 1 | 41 | 1 | 27 | 368.310 B |
| 06 | 5 | 42 | 2 | 39 | 1 | 31 | 530.011 B |
| 07 | 6 | 39 | 2 | 35 | 2 | 37 | 589.877 B |
| 08 | 7 | 40 | 1 | 37 | 2 | 9 | 204.526 B |
| **Total** | **0–7** | **350** | **12** | **326** | **12** | **231** | **3.568.816 B** |

---

## Relatório Técnico

O relatório técnico completo (8 páginas em A4) está disponível em `docs/relatorio.pdf` e em formato Markdown em `docs/relatorio.md`.
