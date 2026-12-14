# Decisões técnicas

O motor foi projetado para leitura de vídeos autorizados, sem identificação pessoal. A prioridade foi encontrar checkpoints visuais recuperáveis e executar a inferência com pesos reais. O caminho comum aos dois idiomas é a extração de recortes de boca. O idioma determina a rede e o alfabeto.

## Caminho dos dados

1. O frontend nativo em HTML, CSS e JavaScript envia o arquivo bruto por HTTP para o loopback. O nome original aparece na tela, sem participação na inferência. FastAPI grava o contêiner em uma pasta temporária privada, com nome interno aleatório. O player não abre o original.
2. O FFmpeg desativa áudio, legendas e dados na entrada e na saída. Mapeia exclusivamente a primeira faixa de vídeo real com `0:V:0`, ignora capas, remove capítulos e não copia metadados. Um contêiner pode exigir leitura de cabeçalhos para identificar as faixas. Nenhum pacote de som é enviado aos modelos. O relógio começa no primeiro quadro. A cópia local tem apenas H.264, 25 fps, CRF 12 e no máximo 1.920 pixels por lado. O servidor descarta o original temporário antes da análise facial. A transcodificação é com perdas e o redimensionamento pode eliminar detalhes em bocas muito pequenas.
3. O Face Landmarker do MediaPipe usa o quadro para localizar até seis rostos. A seleção persiste por centro e tamanho da caixa anterior. Empates ou saltos incompatíveis suspendem o rastreamento. Após 15 quadros perdidos, o restante do intervalo fica sem rastreamento até nova seleção. Não há reconhecimento de identidade, banco de rostos nem vetores de identidade. Cortes ou trocas de posição podem enganar essa associação geométrica.
4. Centros dos olhos, nariz e boca orientam uma transformação de similaridade. A forma é suavizada com até seis vizinhos de cada lado e a posição segue o quadro atual. A geometria média deriva da referência do Auto-AVSR. As coordenadas servem para localização e controle de qualidade. O único tensor de imagem entregue ao reconhecedor contém a região perioral estabilizada de 88 × 88 em cinza. O modelo recebe intensidade dividida por 255, com média 0,421 e desvio 0,165. Inicialmente considerou-se super-resolução. Não houve evidência de ganho que justificasse alterar detalhes do movimento.
5. A segmentação procura pausas de abertura labial, perda de rastreamento e pontos de baixo movimento entre cerca de 7 e 10 segundos. Um segmento contém no máximo 250 quadros. A detecção de atividade é heurística e pode confundir expressões, mastigação ou movimentos silenciosos com fala. A ausência de movimentos suficientes gera abstenção. Uma pausa pode cortar uma palavra.
6. Os indicadores usam largura em pixels, contraste, variância do laplaciano, deslocamento do nariz em relação aos olhos, variação de abertura e recorte fora da tela. O deslocamento é um índice sem unidade, não uma medida em graus. Os limiares estão em `engine/pipeline.py`. São heurísticas de rejeição e não probabilidades. A rede também precisa emitir conteúdo no ramo CTC. Regiões inválidas não são preenchidas com frases geradas por um modelo de língua.
7. O decodificador gera a hipótese e alternativas. A interface compara as palavras com as duas primeiras alternativas, destaca divergências e mostra CTC, leitura visual com atenção e eventual reordenação linguística. A forma das palavras é aprendida com dados de treinamento. Mesmo o CTC pode incorporar padrões de linguagem. Acordo entre saídas da mesma rede não equivale a uma segunda verificação independente.
8. A interface mantém as edições e monta os quatro formatos localmente. Os horários seguem limites de quadros, não alinhamento fonema a fonema. A visualização usa a trajetória amostrada a cada três quadros. A rede recebe os recortes de todos os quadros do trecho.

## Redes e perfis

| Perfil | Português | Inglês |
|---|---|---|
| Rápido | CMU-MOSEAS PT, busca com largura 3 | Auto-AVSR ONNX INT8, CTC guloso em CPU |
| Equilibrado | Mesma rede, largura 8 | Auto-AVSR completo em FP32, largura 5 |
| Busca ampliada | Mesma rede, largura 20 | Modelo completo, largura 12 |
| Automático | Equilibrado acima de 2,5 GiB disponíveis, rápido nos demais casos | Mesma política, com retorno à versão leve se faltarem os pesos completos |

A busca ampliada dá mais opções ao decodificador. A avaliação não demonstrou superioridade sobre o equilibrado, por isso seu nome não promete precisão máxima. Em inglês sem o modelo completo, todos os perfis usam o caminho INT8. A interface indica a variante. A memória livre e o trabalho simultâneo no computador podem alterar a decisão do perfil automático entre análises. Para comparações reproduzíveis fixe o perfil, o dispositivo e as versões.

A versão portuguesa de 43 símbolos usa convolução espaço-temporal, ResNet, Conformer e um decodificador Transformer. A versão inglesa completa usa 5.049 unidades de subpalavra. A busca conjunta soma as pontuações de CTC e atenção com pesos 0,1 e 0,9. O CTC direto colapsa repetições antes de descartar o símbolo vazio. A rede ONNX em inglês contém o codificador e a saída CTC, sem o decodificador de atenção. Não há tradução.

No português, o auxiliar opcional pontua as sequências terminadas do feixe visual com um Transformer textual de 16 camadas. A soma das log-probabilidades do auxiliar recebe peso 0,25, valor experimental. A saída final precisa ser uma sequência completa já gerada pelo caminho visual. Isso limita a influência linguística, mas ainda pode privilegiar uma leitura errada. A configuração de referência dos autores usa fusão durante a busca e outros parâmetros. Os resultados publicados não são as métricas deste programa.

## Recursos e isolamento

- O servidor escuta apenas em 127.0.0.1. Ele valida Host, origem e cabeçalho da API, utiliza identificadores aleatórios, rejeita cache de respostas e não carrega fontes, scripts, telemetria ou serviços externos. A cópia silenciosa usa um endereço de sessão opaco. Outro processo local com acesso à conta ou ao sistema pode ter acesso aos arquivos. A aplicação não oferece autenticação multiusuário nem isolamento de sistema operacional.
- O upload é incremental. O servidor limita o espaço pelo disco disponível e interrompe a conversão quando ele se esgota. Evite arquivos desconhecidos ou danificados. A verificação não elimina todos os riscos de contêineres malformados.
- Uma fila serializa o processamento pesado. O detector trabalha com uma janela curta, o modelo é carregado sob demanda e no máximo uma rede visual permanece residente por vez. Os resultados, miniaturas e coordenadas crescem com a duração. Arquivos muito extensos ainda podem exigir muito tempo e espaço. A interface não é um editor de múltiplos projetos.
- O progresso de análise considera frações de quadros rastreados e decodificados, com peso igual para cada etapa. A ETA depende da vazão observada. Não é uma medição do progresso interno de cada operação da rede. O cancelamento é cooperativo nos pontos de controle.
- A exclusão remove a pasta da sessão e libera a rede residente. A página tenta excluir a sessão ao sair. O encerramento normal do servidor limpa a área temporária. Uma queda de energia pode deixar resíduos. Edições, exportações e diretórios escolhidos pelo usuário fora do aplicativo não são apagados.
- Aceleração NVIDIA opcional com PyTorch e retorno à CPU em caso de RuntimeError no caminho CUDA. Os limiares iniciais são 1.200 ou 2.500 MiB livres para PT e EN completo. A aceleração não foi medida. DirectML, ROCm, OpenVINO e MPS não foram ativados, sem evidência experimental de correção e benefício para estas operações e modelos. A versão INT8 usa ONNX Runtime CPU.
- A inferência não busca arquivos pela internet. A verificação SHA-256 antecede o uso dos ativos. O carregamento PyTorch usa `weights_only=True` e correspondência estrita de parâmetros. A lista de pesos fica em `engine/assets.py`.

## Alternativas estudadas

| Caminho | Evidência e decisão |
|---|---|
| VSR multilíngue de Ma e colaboradores | Pesos em português acessíveis, vocabulário acentuado, inferência visual comprovada no processo local. A entrada no repositório menciona WER de 51,4% em CMU-MOSEAS. Não equivale a uma medição de PT-BR neste app. |
| Auto-AVSR completo e ONNX | As duas versões foram executadas. A versão completa errou menos palavras em ambas as amostras inglesas. A leve tem menor custo de memória e tempo. |
| LMD-VSR | Os autores listam português com WER de 69,3% no mTEDx. A implementação depende de outros componentes e checkpoints. Não foi executada. Corpora e configurações diferentes impedem ordenar os trabalhos só pelos números. |
| AV-HuBERT, MuAViC e aprendizado autossupervisionado | Oferecem representações e opções de transferência. Um modelo treinado com som pode servir se existir caminho visual validado. O rótulo AVSR não assegura esse comportamento. Não se habilitou um caminho que requer áudio, nem se criou uma faixa silenciosa artificial. |
| VALLR e outros modelos com decodificação linguística ampla | Alternativa de previsão de fonemas e tradução de fonemas para palavras. Pontuações inglesas publicadas não validam inferência em português. Priorizou-se a ligação rastreável entre a lista de candidatos e a saída. |
| Visemas isolados e classificadores de palavras fechadas | Úteis para vocabulários limitados. Não resolvem sozinhos a fala contínua solicitada. Fonemas diferentes podem compartilhar visemas. |
| Combinar modelos, restauração, ajuste fino | Não houve comparação independente que justificasse combinar saídas ou sintetizar detalhes faciais. Para PT-BR, faltou um corpus autorizado amplo de vídeo com transcrição, locutores e partições independentes. Nenhuma etapa de treinamento foi executada. |

Para evoluir em PT-BR, separe locutores e gravações por conjunto, teste diferentes sotaques, câmeras e velocidades e preserve um teste intocado. Ajuste primeiro o decodificador de caracteres e depois as últimas camadas visuais, com avaliação de WER, CER e cobertura. Compare reordenação ligada e desligada nos mesmos trechos. Não reutilize os exemplos de demonstração para anunciar generalização.

## Módulos

| Arquivo | Responsabilidade |
|---|---|
| `server.py` | Sessão, API, fila, progresso, mídia local e limpeza |
| `engine/media.py` | Fronteira do FFmpeg e decodificação da cópia muda |
| `engine/vision.py` | Localização, rastreamento e transformação |
| `engine/pipeline.py` | Segmentação, avaliação, abstenção e montagem |
| `engine/decode.py` | Seleção, carregamento, CTC, atenção e reordenação |
| `engine/assets.py`, `models.py` | Catálogo, integridade e obtenção dos pesos |
| `vendor/espnet` | Componentes de inferência adaptados da implementação de pesquisa |
| `web` | Interface e exportadores sem etapa de build |
| `tests`, `bench` | Testes funcionais, integração e avaliação |

Para trocar a rede, implemente a interface de `Reader.read` mantendo a entrada exclusiva de recortes uint8 em T × 88 × 88, atualize a política, os ativos e a interface. Se o novo modelo exigir outro tamanho ou taxa, adapte a preparação e revalide a independência antes de ativá-lo.
