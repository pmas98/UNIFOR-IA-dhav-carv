# Relatório Técnico — Ferramenta Forense para Recorte (*Carving*), Catalogação e Reconstrução de Vídeos DHAV

**Projeto:** Extração Forense de Frames DHAV a partir de Imagem Bruta de Disco (`img.dd`)  
**Equipe:** Pedro Gabriel Carvalho Fernandes e Ian de Siqueira Vasconcelos  
**Linguagem:** Python 3 (Biblioteca Padrão) + FFmpeg  
**Evidência Validada:** `img.dd` (`10.132.994` bytes | SHA-256: `4704e011...924bf6a`)  

---

## Resumo

Sistemas de Circuito Fechado de Televisão (CFTV) baseados em gravadores digitais de vídeo (*Digital Video Recorders* — DVRs) frequentemente gravam suas filmagens diretamente no disco bruto, sem um sistema de arquivos convencional, adotando encapsulamentos proprietários como o formato **DHAV**. Em análises de computação forense, a recuperação desses vídeos depende de técnicas de *file carving* sobre cópias bit a bit (`.dd`). Entretanto, abordagens ingênuas que procuram a assinatura inicial `DHAV` e o rodapé final `dhav` falham silenciosamente sempre que o rodapé está ausente ou sobrescrito — descartando evidências ou mesclando frames distintos sem acusar erro.

Este relatório apresenta o projeto, a fundamentação teórica, a arquitetura modular orientada pelos princípios **SOLID** exclusivamente em biblioteca padrão do Python (`main.py`, `schema.py`, `decode.py`, `scan.py`, `db.py` e `video.py`) e a validação experimental da ferramenta. A solução combina cálculo de integridade SHA-256 em blocos de 1 MiB, varredura de alta velocidade com mapeamento em memória somente leitura (`mmap.ACCESS_READ`), decodificação de cabeçalhos em *little-endian* (`struct`), extração bit a bit de timestamps de 32 bits, delimitação determinística de fronteiras em três regras, organização em diretórios com `pathlib`, catalogação segura contra *SQL Injection* em SQLite e reconstrução de vídeos por câmera via **FFmpeg**. Na validação sobre `img.dd`, a ferramenta recuperou com 100% de precisão todos os **350 frames** distribuídos em **8 câmeras**, no intervalo exato de **16/06/2017 21:55:12 a 21:55:23**, alcançando ganho de desempenho de **~100x** com `mmap.find()` e produzindo **8 arquivos MP4** (`H.264 High`, `1280×720`) integralmente decodificáveis.

---

## 1. Introdução e Contextualização Forense

Gravadores DVR são dispositivos embarcados responsáveis por capturar, comprimir e armazenar simultaneamente o fluxo de vídeo de múltiplas câmeras de vigilância. Para otimizar gravações contínuas em ciclos sobrescritos (*ring buffer*), muitos fabricantes gravam os dados diretamente no disco no formato proprietário **DHAV**, sem utilizar sistemas de arquivos padrão como NTFS, FAT32 ou ext4.

Quando um perito recebe uma imagem forense `.dd` (cópia fiel byte a byte do meio de armazenamento), não há pastas, tabela de alocação, nomes de arquivos ou extensões: existe apenas uma sequência contígua de bytes. Dentro dessa massa binária, os vídeos são segmentados em unidades discretas denominadas **frames**, cada qual estruturado em três partes nominais:

1. **Cabeçalho (`DHAV` em maiúsculas):** 24 bytes fixos (seguidos opcionalmente por bytes de extensão), contendo a assinatura `44 48 41 56`, tipo do frame, canal (câmera), número de sequência, tamanho total declarado e data/hora compactada.
2. **Carga útil (*payload*):** vídeo comprimido em **H.264** (NAL units iniciando em `00 00 00 01`), áudio ou metadados de texto.
3. **Rodapé (`dhav` em minúsculas):** 8 bytes finais compostos pela assinatura `64 68 61 76` (`dhav`) seguida de um inteiro de 32 bits em *little-endian* repetindo o tamanho total do frame.

### 1.1 O Problema da Ausência do Rodapé

Na prática pericial — seja por sobrescrita parcial de setores, formatação rápida ou variação de firmware do DVR — o rodapé `dhav` frequentemente não está presente. Uma ferramenta ingênua que busca `DHAV` para o início e `dhav` para o fim sofre de dois modos de falha silenciosos:

- **Fusão indevida de frames:** se o rodapé do frame $N$ sumiu, a busca por `dhav` atravessa o frame $N$, invade o frame $N+1$ e só para no rodapé seguinte, gerando um arquivo corrompido que mescla dois quadros.
- **Descarte total:** se nenhum rodapé `dhav` existir até o fim do arquivo (`find` retorna `-1`), o algoritmo descarta o frame inteiro — ou toda a imagem — sem lançar exceção, encerrando normalmente com resultado errado.

A inspeção forense de `img.dd` comprova a gravidade do problema: dos **350 frames** presentes na imagem, **0 (zero) possuem rodapé `dhav`**. Uma implementação dependente do rodapé recuperaria zero frames. A questão central deste trabalho é, portanto: **como determinar de forma confiável o término de cada frame DHAV sem confiar na existência do rodapé?**

---

## 2. Fundamentação Técnica e Peças da Biblioteca Padrão

Seguindo os princípios de portabilidade, auditabilidade pericial e ausência de dependências externas, toda a lógica de *carving* e catalogação foi construída exclusivamente com módulos nativos do Python.

### 2.1 Integridade Criptográfica com SHA-256 em Blocos (`hashlib`)

Na cadeia de custódia digital, toda evidência deve ser identificada por sua impressão digital criptográfica antes do processamento. A alteração de um único bit na imagem muda completamente o resumo SHA-256. Para escalar igualmente para imagens de 10 MiB ou 500 GiB, a leitura não é feita integralmente em RAM: o arquivo é lido em blocos fixos de **1 MiB** (`1.048.576` bytes), alimentando incrementalmente o objeto `hashlib.sha256()`.

O hash obtido é persistido no banco SQLite (`db.py`). Em execuções futuras, antes de iniciar a varredura, a ferramenta consulta se aquele SHA-256 já foi catalogado; em caso positivo, alerta o usuário exibindo o nome anterior, a quantidade de frames e a data de processamento, perguntando se deseja reprocessar (`[s/N]`).

### 2.2 Mapeamento em Memória Somente Leitura (`mmap`)

A abordagem linear ingênua de percorrer o arquivo byte a byte (posicionar, ler 4 bytes, comparar com `b"DHAV"`, avançar 1 byte) impõe alto custo de chamadas ao interpretador Python. Em contraste, o módulo `mmap` mapeia o arquivo no espaço de endereçamento virtual do processo, permitindo que o sistema operacional carregue sob demanda apenas as páginas efetivamente acessadas.

Duas propriedades são decisivas para a perícia:
1. **Proteção contra escrita (`mmap.ACCESS_READ`):** o mapeamento somente leitura impede qualquer modificação acidental da imagem original; tentativas de atribuição resultam imediatamente em `TypeError`.
2. **Desempenho nativo (`mm.find(b"DHAV", pos)`):** o método `.find()` executa a busca em código C otimizado diretamente sobre o buffer mapeado, retornando o deslocamento exato ou `-1` quando não há mais ocorrências.

### 2.3 Estrutura do Cabeçalho DHAV, *Endianness* e `struct`

Valores inteiros multibyte podem ser representados em *big-endian* ou *little-endian*. O formato DHAV adota **little-endian** (byte menos significativo primeiro). Por exemplo, a sequência `B1 04 00 00` corresponde a `0x000004B1 = 1201` em *little-endian*, enquanto uma leitura incorreta em *big-endian* produziria `2.969.829.376`.

Utilizando `struct.Struct("<4sBBBBIIIHBB")` (o prefixo `<` indica *little-endian*), os 24 bytes fixos do cabeçalho são desempacotados em uma única operação:

| Offset | Tamanho | Formato | Campo | Descrição |
| :---: | :---: | :---: | :--- | :--- |
| `0` | 4 B | `4s` | `signature` | Assinatura fixa `DHAV` (`44 48 41 56`) |
| `4` | 1 B | `B` | `frame_type` | `0xFD` = I-frame (chave); `0xFC` = P-frame (dependente); `0xF1` = Texto/Metadado |
| `5` | 1 B | `B` | `subtype` | Subtipo do quadro |
| `6` | 1 B | `B` | `channel` | Índice do canal baseado em zero (`câmera = canal + 1`) |
| `7` | 1 B | `B` | `subchannel` | Subcanal |
| `8` | 4 B | `I` | `sequence` | Número de sequência (`uint32` LE) |
| `12` | 4 B | `I` | `header_size` | Tamanho total declarado do frame (`uint32` LE) |
| `16` | 4 B | `I` | `timestamp_raw` | Data e hora compactadas em 32 bits (`uint32` LE) |
| `20` | 2 B | `H` | `ms` | Milissegundos (`uint16` LE) |
| `22` | 1 B | `B` | `ext_len` | Comprimento do cabeçalho estendido (em `img.dd`, `12` bytes) |
| `23` | 1 B | `B` | `checksum` | Checksum simples do cabeçalho |

### 2.4 Decodificação Bit a Bit do Timestamp de 32 Bits

No módulo `decode.py`, os seis campos temporais compactados em 32 bits são extraídos do bit mais alto (31) ao mais baixo (0) utilizando exclusivamente deslocamento à direita (`>>`) e máscara AND (`&`):

| Campo | Bits | Posição | Deslocamento | Máscara | Expressão em Python |
| :--- | :---: | :---: | :---: | :---: | :--- |
| Ano | 6 | 31..26 | `>> 26` | `0x3F` | `((ts >> 26) & 0x3F) + 2000` |
| Mês | 4 | 25..22 | `>> 22` | `0x0F` | `(ts >> 22) & 0x0F` |
| Dia | 5 | 21..17 | `>> 17` | `0x1F` | `(ts >> 17) & 0x1F` |
| Hora | 5 | 16..12 | `>> 12` | `0x1F` | `(ts >> 12) & 0x1F` |
| Minuto | 6 | 11..6 | `>> 6` | `0x3F` | `(ts >> 6) & 0x3F` |
| Segundo | 6 | 5..0 | `>> 0` | `0x3F` | `ts & 0x3F` |

Evitar a conversão para string binária elimina erros de índice e torna a operação mais curta e direta. No primeiro frame de `img.dd`, os bytes `CC 5D A1 45` (*little-endian* `0x45A15DCC`) resultam exatamente em `2017-06-16 21:55:12`.

### 2.5 As Três Regras de Delimitação de Fronteiras

No módulo `scan.py`, cada frame iniciado no offset `start` é delimitado combinando dois candidatos — o tamanho declarado (`start + header_size`) e a próxima assinatura `DHAV` (`next_offset`, ou `file_size` no último frame):

1. **Regra 1 (Uso do tamanho declarado quando válido):** se `header_size >= 24`, considera-se `start + header_size`, evitando engolir lacunas de espaço não alocado (*slack space*).
2. **Regra 2 (Limite absoluto na próxima assinatura ou EOF):** o fim efetivo é `end = min(start + header_size, next_offset, file_size)`. Assim, tamanhos absurdos ou a ausência dos 8 bytes de rodapé nunca fazem o recorte invadir o frame seguinte.
3. **Regra 3 (Remoção condicional do rodapé):** a função `strip_footer()` verifica se o trecho termina com `b"dhav"` (rodapé de 8 ou 4 bytes) e o deixa de fora do arquivo gravado.

### 2.6 Organização com `pathlib` e Persistência Segura em SQLite

As pastas por câmera (`camera_01` a `camera_08`) são criadas via `cam_dir.mkdir(parents=True, exist_ok=True)` e cada frame é gravado com `frame_path.write_bytes()`, sem recorrer a `os.system`. No módulo `db.py`, todas as instruções `SELECT`, `INSERT` e `DELETE` utilizam marcadores `?`, garantindo que entradas externas sejam sempre tratadas como dados literais pelo SQLite (imunidade a *SQL Injection*) e preservando tanto o `header_size` original quanto o `carved_size` efetivamente gravado.

---

## 3. Arquitetura Modular e Princípios SOLID

Para maximizar coesão, testabilidade e manutenção, o sistema foi decomposto em seis módulos independentes seguindo o Princípio da Responsabilidade Única (SRP) e baixo acoplamento:

1. **`schema.py`:** centraliza os contratos de dados imutáveis (`FrameHeader`, `DhavFrame`) e o dicionário `FRAME_TYPE_NAMES`.
2. **`decode.py`:** isola a decodificação temporal bit a bit (`decode_dhav_timestamp`).
3. **`scan.py`:** concentra toda a leitura binária somente leitura (`scan_signatures`), a lógica das três regras (`save_frames`) e a remoção de rodapé (`strip_footer`).
4. **`db.py`:** encapsula o acesso ao SQLite (`init_db`, `get_existing_image`, `save_to_db`) com transações atômicas e consultas parametrizadas.
5. **`video.py`:** isola a montagem dos fluxos por câmera (`assemble_videos`) e a descoberta/execução do FFmpeg (`find_ffmpeg`).
6. **`main.py`:** atua exclusivamente como orquestrador do fluxo de execução, declarando `IMAGE_PATH = Path("./img.dd")` na raiz e coordenando integridade (SHA-256), verificação de duplicidade, *carving*, persistência e conversão de vídeo.

---

## 4. Validação Experimental com `img.dd`

A execução de `python main.py` sobre `img.dd` (`10.132.994` bytes) atendeu a todos os critérios de validação exigidos.

### 4.1 Verificação de Integridade e Reprocessamento

- **SHA-256 calculado pela ferramenta:** `4704e011060d0a05104a676e99c5f4ae743314c4d9b26033de0303b38924bf6a`
- **SHA-256 via `certutil -hashfile img.dd SHA256`:** `4704e011060d0a05104a676e99c5f4ae743314c4d9b26033de0303b38924bf6a` (idêntico).
- **Reexecução:** na segunda execução sobre o mesmo arquivo, a ferramenta identificou o hash em `dhav_catalog.db` (`img.dd`, `350` frames) e perguntou `Deseja reprocessar? [s/N]`, cancelando quando respondido `n` e reprocessando de forma limpa quando respondido `s`.

### 4.2 Resultados do *Carving* por Câmera e Tipo de Frame

Foram recuperados exatamente **350 frames** distribuídos em **8 câmeras**, no intervalo de **`2017-06-16 21:55:12`** a **`2017-06-16 21:55:23`**:

| Câmera | Canal | Total | I-frames (`0xFD`) | P-frames (`0xFC`) | Metadados (`0xF1`) | Intervalo Temporal |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| 01 | 0 | 92 | 3 | 87 | 2 | `21:55:12` -> `21:55:23` |
| 02 | 1 | 25 | 1 | 23 | 1 | `21:55:21` -> `21:55:23` |
| 03 | 2 | 29 | 1 | 27 | 1 | `21:55:21` -> `21:55:23` |
| 04 | 3 | 40 | 1 | 37 | 2 | `21:55:20` -> `21:55:23` |
| 05 | 4 | 43 | 1 | 41 | 1 | `21:55:20` -> `21:55:23` |
| 06 | 5 | 42 | 2 | 39 | 1 | `21:55:20` -> `21:55:22` |
| 07 | 6 | 39 | 2 | 35 | 2 | `21:55:20` -> `21:55:22` |
| 08 | 7 | 40 | 1 | 37 | 2 | `21:55:20` -> `21:55:23` |
| **Total** | **0–7** | **350** | **12** | **326** | **12** | **`2017-06-16 21:55:12` -> `21:55:23`** |

### 4.3 Análise das Anomalias Encontradas na Imagem

A análise de `img.dd` evidenciou a atuação conjunta das regras de delimitação:

1. **Ausência absoluta de rodapé (`350/350` frames):** nenhuma ocorrência de `b"dhav"` existe na imagem. Em **345 frames**, o próximo cabeçalho `DHAV` inicia exatamente `header_size - 8` bytes após o frame atual; nesses casos, a **Regra 2** (`next_offset`) impediu invasão dos 8 bytes do cabeçalho seguinte.
2. **Cinco lacunas extensas de espaço não alocado:** nos índices `27`, `66`, `269`, `307` e `347`, a distância até a próxima assinatura `DHAV` varia de **470 KB a 1,62 MB**, muito acima do tamanho real do frame (`7,3 KB` a `131 KB`). Nesses 5 casos, a **Regra 1** (`start + header_size`) impediu incorporar megabytes de lixo binário nos fluxos H.264.

| Índice | Offset | Câmera | Tipo | `header_size` | Distância até próximo `DHAV` | Lacuna evitada |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| 27 | `382.524` | 1 | `0xFC` | `7.310 B` | `470.545 B` | `463.235 B` |
| 66 | `1.344.504` | 1 | `0xFD` | `131.188 B` | `554.262 B` | `423.074 B` |
| 269 | `4.353.539` | 6 | `0xFD` | `128.730 B` | `1.587.720 B` | `1.458.990 B` |
| 307 | `6.523.717` | 7 | `0xFC` | `7.787 B` | `1.619.630 B` | `1.611.843 B` |
| 347 | `8.622.000` | 8 | `0xFC` | `8.627 B` | `1.510.882 B` | `1.502.255 B` |

### 4.4 Benchmark de Desempenho (`mmap.find` vs Byte a Byte)

Na máquina de validação, a busca pelas 350 assinaturas `DHAV` em `img.dd` (`10,13 MB`) apresentou:

- **Busca ingênua byte a byte em Python:** `1.888,88 ms` (`350` ocorrências).
- **Busca com `mmap.find()` (somente leitura):** `18,71 ms` (`350` ocorrências).
- **Aceleração obtida:** **101,0x mais rápido**.

---

## 5. Reconstrução de Vídeo e Integração com FFmpeg

Os frames `0xFD` iniciam com NAL unit H.264 `00 00 00 01 67` (SPS/PPS/IDR) e os frames `0xFC` com `00 00 00 01 01` ou `00 00 00 01 61`, enquanto os 12 frames `0xF1` contêm texto (`TEXTD`).

O módulo `video.py` agrupa os frames de vídeo por câmera, ordena por `(sequence, timestamp_raw, offset)`, inicia no primeiro I-frame (`0xFD`), extrai o fluxo elementar `.h264` (removendo `24 + ext_len` bytes de cabeçalho DHAV) e também gera `.dav` com rodapé de 8 bytes reconstruído, entregando cada `.h264` ao **FFmpeg** (`-r 10 -f h264 -i camera_XX.h264 -c:v copy camera_XX.mp4`). Todos os **8 vídeos MP4** foram verificados com decodificação integral (`ffmpeg -i camera_XX.mp4 -f null -`), retornando `rc=0` e zero erros:

| Vídeo Gerado | Codec / Perfil | Resolução | Quadros Decodificados | Duração (@10 fps) | Tamanho MP4 | Status |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| `camera_01.mp4` | H.264 (High), `yuv420p` | `1280×720` | 78 | `7,80 s` | `1.079.168 B` | OK (`rc=0`) |
| `camera_02.mp4` | H.264 (High), `yuv420p` | `1280×720` | 15 | `1,50 s` | `254.925 B` | OK (`rc=0`) |
| `camera_03.mp4` | H.264 (High), `yuv420p` | `1280×720` | 25 | `2,50 s` | `343.097 B` | OK (`rc=0`) |
| `camera_04.mp4` | H.264 (High), `yuv420p` | `1280×720` | 9 | `0,90 s` | `198.902 B` | OK (`rc=0`) |
| `camera_05.mp4` | H.264 (High), `yuv420p` | `1280×720` | 27 | `2,70 s` | `368.310 B` | OK (`rc=0`) |
| `camera_06.mp4` | H.264 (High), `yuv420p` | `1280×720` | 31 | `3,10 s` | `530.011 B` | OK (`rc=0`) |
| `camera_07.mp4` | H.264 (High), `yuv420p` | `1280×720` | 37 | `3,70 s` | `589.877 B` | OK (`rc=0`) |
| `camera_08.mp4` | H.264 (High), `yuv420p` | `1280×720` | 9 | `0,90 s` | `204.526 B` | OK (`rc=0`) |

---

## 6. Conclusão

A ferramenta modular desenvolvida em Python puro demonstrou ser capaz de realizar *file carving* forense confiável, rápido e auditável de vídeos DHAV sem depender de bibliotecas externas. A aplicação conjunta das três regras de delimitação superou tanto a ausência integral de rodapés `dhav` nos 350 frames de `img.dd` quanto as cinco lacunas de espaço não alocado de até 1,62 MB, permitindo a catalogação segura em SQLite e a reconstrução completa das 8 câmeras em vídeos MP4 reproduzíveis pelo FFmpeg.

---

## Referências

1. Python Software Foundation. *Python 3 Standard Library Documentation* (`hashlib`, `mmap`, `struct`, `pathlib`, `sqlite3`, `subprocess`). Disponível em: https://docs.python.org/3/library/
2. FFmpeg Project. *FFmpeg Formats & Codecs Documentation (DHAV / H.264 / MP4)*. Disponível em: https://ffmpeg.org/documentation.html
3. ITU-T Recommendation H.264. *Advanced Video Coding for Generic Audiovisual Services*.
4. Carrier, B. *File System Forensic Analysis*. Addison-Wesley Professional, 2005.
