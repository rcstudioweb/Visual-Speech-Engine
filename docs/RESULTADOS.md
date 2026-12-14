# Relatório de validação

**14 de dezembro de 2026 · Visual Speech Engine 1.0**

O sistema executou leitura visual nos dois idiomas. A avaliação quantitativa mais ampla foi em inglês, com bocas previamente recortadas. A avaliação de português foi um ensaio de integração e sensibilidade em um único vídeo. Não se pode usar o índice inglês como estimativa para português ou vídeo bruto.

## Inglês com recortes prontos

Foram processados 300 itens distintos do espelho LRS3, 2.174 palavras e 670,6 segundos. Os seis primeiros itens da parte inicial foram reservados para desenvolvimento. O primeiro ensaio comparou três configurações nos índices 661 a 760. O segundo avaliou os dois perfis principais nos índices 761 a 960, depois da escolha do padrão. O programa leu as colunas de índice, vídeo e referência. Somente o recorte chegou à rede. Os rótulos serviram à avaliação após a predição. A revisão dos dados de treinamento dos pesos de terceiros não foi possível.

| Amostra | Configuração | WER ↓ | CER ↓ | Frases exatas | Sem saída | Tempo total | Pico RSS |
|---|---|---:|---:|---:|---:|---:|---:|
| 100 | Rápido INT8 | 33,77% | 22,07% | 21 | 0 | 9,65 s | 625 MiB |
| 100 | Equilibrado FP32 | 25,40% | 16,92% | 36 | 0 | 69,60 s | 2.418 MiB |
| 100 | Busca ampliada FP32 | 25,54% | 17,00% | 36 | 0 | 110,73 s | 2.336 MiB |
| 200 adicionais | Rápido INT8 | 28,63% | 18,92% | 48 | 1 | 18,01 s | 724 MiB |
| 200 adicionais | Equilibrado FP32 | 24,11% | 15,75% | 83 | 1 | 136,53 s | 2.476 MiB |

No agregado dos dois ensaios, o equilibrado teve **533 erros em 2.174 palavras, WER de 24,52% e CER de 16,12%**. O rápido teve 658 erros, WER de 30,27% e CER de 19,92%. A taxa de saída vazia foi 1/300 nos dois. O equilibrado acertou exatamente 119 das 300 frases após normalização. Ainda houve pelo menos um erro em 181 frases. O agregado descreve as duas amostras e inclui a parte usada na escolha do perfil.

Nos primeiros 100 recortes, o CTC direto em FP32 teve WER de 34,20%, contra 33,77% do CTC em INT8. A vantagem observada do perfil equilibrado veio da busca conjunta com atenção. Só trocar a precisão numérica não demonstrou ganho. A busca ampliada cometeu um erro de palavra a mais que a equilibrada e levou mais tempo. Essa diferença pequena não estabelece superioridade universal.

### Incerteza

Nos 200 adicionais, quando o CTC FP32 e a hipótese visual com atenção coincidiram após normalização, 48 de 64 frases estavam exatas. Quando divergiram, 35 de 136 estavam exatas. Isso justifica alertar sobre discordância. Há erros mesmo no grupo de acordo e os dois caminhos compartilham pesos. Não houve calibração de confiança por palavra nem validação em outros domínios. A interface não converte os sinais em percentuais de acerto.

## Português e vídeo completo

Foi usado um trecho público de demonstração de Ma e colaboradores, com 18 palavras de referência. A faixa inferior com texto e a imagem lateral foram retiradas antes da análise. O vídeo vem de GIF com paleta reduzida e marcas gráficas do próprio exemplo. A referência foi registrada separadamente no script de avaliação. O trecho normalizado durou 6,32 s. O percurso incluiu detecção de rosto, rastreamento, recorte e decodificação.

O perfil equilibrado obteve **6 erros de palavra em 18** e 24 erros de caractere em 97. A saída CTC direta teve 10 erros de palavra. A reordenação opcional manteve o mesmo número de erros no clipe original. Um erro ilustrativo foi interpretar “o amanhã” como “o amor”. É uma alteração importante de sentido, mesmo numa leitura que parece fluente. A amostra é de desenvolvimento e não valida o PT-BR.

| Variação do mesmo trecho | WER visual | WER após reordenação | CER final | Trechos recusados |
|---|---:|---:|---:|---:|
| Original | 33,33% | 33,33% | 24,74% | 0/1 |
| Metade da resolução em cada eixo | 38,89% | 38,89% | 23,71% | 0/1 |
| Redução de brilho e contraste | 44,44% | 33,33% | 24,74% | 0/1 |
| Compressão H.264 forte, CRF 45 | 88,89% | 94,44% | 73,20% | 0/1 |
| Duração multiplicada por 0,80 | 50,00% | 33,33% | 19,59% | 0/1 |
| Duração multiplicada por 1,25 | 33,33% | 33,33% | 25,77% | 0/1 |
| Faixa preta na boca | 100% | 100% | 100% | 4/4 |
| Deformação de perspectiva em 2D | 33,33% | 33,33% | 21,65% | 0/1 |
| Quadro congelado | 100% | 100% | 100% | 1/1 |

Nas duas linhas sem saída, toda a referência conta como deletada. A retenção da referência no teste congelado é um controle de abstenção, sem significado como métrica de fala do quadro parado. As transformações são correlacionadas e podem introduzir nova compressão. Não constituem nove amostras independentes. A deformação 2D não é uma rotação real da cabeça. A piora com compressão mostra que a triagem não elimina todas as leituras ruins. O auxiliar textual ficou desligado por padrão.

Um segundo vídeo bruto de demonstração, agora em inglês, teve 8,44 s, 22 palavras e três segmentos. Houve duas abstenções, uma perda curta do rosto e um trecho muito de perfil. O WER global foi 31,82%, incluindo as omissões. A recusa pode proteger contra texto inventado ao custo de perder fala real.

## Independência e testes funcionais

- **Cinco variantes por idioma** em MP4. Sem áudio, tom de 440 Hz, tom de 913 Hz, legenda e título falsos, e uma última combinação de áudio e texto falso. Em ambos os casos, o vídeo-base foi remultiplexado com cópia da faixa visual. Os arquivos normalizados não tinham faixas de áudio, dados ou legendas. Os hashes das regiões recortadas e das saídas completas comparadas pelo script coincidiram nas cinco variantes. Português equilibrado e inglês rápido, CPU. A geração dos tons ocorre só no teste.
- **Contexto externo**. Com as posições geométricas fixadas, inverter pixels fora da região e escrever texto longe dela preservou exatamente a entrada. Alterar a região interna mudou a entrada. A detecção facial analisa o quadro para localizar a boca, portanto uma alteração no fundo pode influenciar a localização. Texto queimado sobre os próprios lábios é uma oclusão e não é eliminado pelo descarte de legendas.
- **Duas pessoas**. Em uma composição das duas amostras lado a lado, cada escolha produziu 40/40 recortes no lado correto. Não foram testados cruzamentos, cortes de câmera complexos ou multidões.
- **10 testes automatizados passaram**. Incluem CTC, cálculo de erros, rejeição de formatos de entrada, seleção espacial, controle de pixels externos, abstenção, partição sem lacunas de 65 mil amostras sintéticas, contêiner inválido, origem e host locais, vídeo preto real, leitura parcial HTTP e exclusão. O pytest emitiu dois avisos de descontinuação oriundos de ferramentas de teste. Não foi processado um filme longo completo.
- **Navegador**. Chrome Headless Shell 151 e Playwright. Interface em 1.360 e 390 pixels de largura, upload do MP4 em português, player mudo com vídeo carregado, inferência, detalhes, navegação, edição, quatro downloads lidos de volta, reprocessamento e exclusão. O teste verificou que o JSON conservou o texto visual anterior à edição.
- **Ambiente**. Linux x86-64 com cerca de 9,7 GiB de RAM disponível no ambiente virtualizado como memória total, CPython 3.12.16, quatro threads na rede, PyTorch 2.8.0+cpu, MediaPipe 0.10.35, OpenCV 5.1.0, ONNX Runtime 1.23.2 e FFmpeg 7.0.2. O pico RSS é amostrado no processo Python a cada 50 ms, sem subprocessos externos nem o navegador. A duração soma as execuções dos itens com primeiro carregamento e sem o tempo de preparar os dados. Os tempos podem incluir concorrência com outros testes.
- **Instalação**. Ambiente Python vazio, instalação CPU, verificação de dependências e execução sintética dos três caminhos. Também se repetiu o download do conjunto reduzido em diretório vazio com o cliente do projeto e conferência de hashes. Os pesos opcionais foram obtidos dos endereços registrados e executados. A resolução de dependências para Windows x64 CPython 3.12 passou em modo de simulação do pip. Não foram medidos Windows nativo, macOS, CUDA, VRAM ou consumo de energia.

## Leitura das métricas

WER e CER são distâncias de Levenshtein somadas e divididas pelo número de palavras ou caracteres de referência. Contam substituições, omissões e inserções. O CER inclui os espaços normalizados. O texto é convertido para minúsculas em NFC e pontuação externa é removida. Acentos e apóstrofos internos permanecem. A WER pode ultrapassar 100% e não é uma probabilidade de acerto. Uma amostra de recortes prontos exclui as dificuldades de escolher o rosto, estabilizar a boca, detectar pausas e rejeitar imagens ruins.

Dados em [inglês](medidas/english.json), [variações de português](medidas/stress.json) e testes de independência em [PT](medidas/inv-pt.json) e [EN](medidas/inv-en.json). Os arquivos agregados excluem os vídeos e os rótulos do LRS3.
