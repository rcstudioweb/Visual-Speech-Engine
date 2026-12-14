# Origem, licenças e literatura

Distribuição destinada a pesquisa individual, estudo privado e avaliação comparativa. Não se presume permissão comercial do conjunto. Mantenha as atribuições e consulte os termos de cada componente e corpus antes de redistribuir ou adaptar. Os pesos e vídeos não estão incluídos no ZIP.

## Código e pesos

- A pasta `vendor/espnet` deriva do [repositório de Pingchuan Ma e colaboradores, revisão 5e1405d](https://github.com/mpc001/Visual_Speech_Recognition_for_Multiple_Languages/tree/5e1405db0ae816509fb312f9a578724c2e0de0c7/espnet). O código fornecido pelo projeto tem [condições de pesquisa e uso não comercial](https://github.com/mpc001/Visual_Speech_Recognition_for_Multiple_Languages/blob/master/LICENSE), preservadas em [LICENSE-Ma.txt](../vendor/LICENSE-Ma.txt). Vários arquivos possuem avisos Apache 2.0, com [texto da licença](../vendor/Apache-2.0.txt). Adaptações locais incluem remoção dos caminhos de áudio e audiovisual do codificador, retirada de módulos não usados, ajustes de compatibilidade com Python 3.12 e NumPy 2 e carregamento de pesos em um adaptador separado. Autores e créditos originais permanecem nos arquivos.
- Os quatro centros geométricos de referência derivam do [pré-processamento do Auto-AVSR](https://github.com/mpc001/auto_avsr/tree/main/preparation/detectors/mediapipe), de Pingchuan Ma e colaboradores, Imperial College London. Código Apache 2.0. A transformação de similaridade desta aplicação foi implementada com NumPy e OpenCV.
- O [Face Landmarker](https://ai.google.dev/edge/mediapipe/solutions/vision/face_landmarker) é obtido do servidor de modelos do Google. A biblioteca MediaPipe é distribuída em Apache 2.0. Não se estende a licença do código automaticamente aos modelos.
- O [catálogo multilíngue](https://github.com/mpc001/Visual_Speech_Recognition_for_Multiple_Languages#model-zoo) fornece os pesos PT e o modelo de língua. O [modelo ONNX](https://huggingface.co/eschmechel/auto-avsr-lrs3-vsr-int8-onnx) declara uso de pesquisa não comercial. O artefato FP32 é um espelho do checkpoint visual LRS3. Não foi confirmada uma licença comercial independente desse espelho.
- As dependências são instaladas separadamente. O executável FFmpeg distribuído por imageio-ffmpeg utiliza codecs que podem ter licenças adicionais. Consulte os [termos do FFmpeg](https://ffmpeg.org/legal.html) e as licenças das distribuições instaladas.

| Nome local | Fonte | Tamanho aproximado |
|---|---|---|
| face.task | [Google, float16 v1](https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task) | 3,8 MB |
| pt.zip | [CMU-MOSEAS V PT WER51.4](https://drive.google.com/file/d/1SkK8pn39WtRhOhQHmG-9R0Xp676XS2Y_/view) | 194,5 MB |
| lm.zip | [lm_pt](https://drive.google.com/file/d/1zqv3qs8DkN_GHZ_aso8Or6AyBgZl06bB/view) | 187,2 MB |
| en.onnx | [lipread_ctc.int8.onnx](https://huggingface.co/eschmechel/auto-avsr-lrs3-vsr-int8-onnx/tree/main) | 203,4 MB |
| tokens.json | [Unidades de subpalavra](https://huggingface.co/eschmechel/auto-avsr-lrs3-vsr-int8-onnx/tree/main) | 78 KB |
| full.pth | [model.pth](https://huggingface.co/Amanvir/LRS3_V_WER19.1/tree/main) | 1.002 MB |
| fullconfig.json | [model.json](https://huggingface.co/Amanvir/LRS3_V_WER19.1/tree/main) | 5,5 KB |

O nome WER de um artefato identifica a origem do peso. Ele não mede a taxa de erro desta aplicação. Para URLs diretas e hashes, consulte [assets.py](../engine/assets.py).

## Referências

1. Ma, Petridis e Pantic. [Visual Speech Recognition for Multiple Languages in the Wild](https://arxiv.org/abs/2202.13084), 2022. Transferência e reconhecimento em vários idiomas.
2. Ma e colaboradores. [End-to-End Audio-Visual Speech Recognition with Conformers](https://arxiv.org/abs/2102.06657), 2021. Arquitetura e busca híbrida.
3. Ma e colaboradores. [Auto-AVSR](https://github.com/mpc001/auto_avsr). Rótulos automáticos de treinamento e variantes de modelos em inglês.
4. Shi e colaboradores. [AV-HuBERT](https://github.com/facebookresearch/av_hubert). Aprendizado autossupervisionado por previsão de unidades ocultas.
5. [MuAViC](https://github.com/facebookresearch/muavic). Dados multilíngues e checkpoints audiovisuais.
6. [LMD-VSR](https://github.com/JeongHun0716/lmd-vsr). Pré-treinamento de decodificador e resultados em mTEDx.
7. [VALLR](https://arxiv.org/abs/2503.21408), 2025. Reconhecimento de fonemas visuais seguido de decodificação linguística.
8. [Leitura da fala do português brasileiro](https://teses.usp.br/teses/disponiveis/59/59134/tde-24062024-163858/pt-br.html), USP, 2024. Estímulos de palavras em PT-BR. Não foi localizado um conjunto aberto de fala contínua validado para uso neste ensaio.
9. [LRS3-TED](https://www.robots.ox.ac.uk/~vgg/data/lip_reading/lrs3.html) e [espelho de avaliação](https://huggingface.co/datasets/mattymchen/lrs3-test). A ficha do espelho é incompleta. Não há autorização de redistribuição presumida. Use apenas dados aos quais tenha acesso autorizado para pesquisa.
10. [Demonstrações dos autores](https://github.com/mpc001/Visual_Speech_Recognition_for_Multiple_Languages/tree/5e1405db0ae816509fb312f9a578724c2e0de0c7/doc). Os vídeos foram recortados para remover as faixas de texto e a miniatura lateral antes da inferência. Apenas as referências de avaliação dos dois trechos foram transcritas separadamente para o script de reprodução.
