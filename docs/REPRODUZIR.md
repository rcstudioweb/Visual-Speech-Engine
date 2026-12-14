# Como repetir os testes

Execute os comandos da raiz do projeto após instalar com `--test`. No PowerShell, use `.\.venv\Scripts\Activate.ps1` se a ativação estiver disponível ou troque `python` por `.\.venv\Scripts\python.exe`. Em Linux e macOS use `. .venv/bin/activate`. Para comparações entre entradas, mantenha o mesmo ambiente e use CPU com quatro threads.

```powershell
$env:VSE_DEVICE="cpu"
$env:VSE_THREADS="4"
python models.py check
python diagnose.py --smoke
python -m pytest -q
```

O teste de API usa o detector real e os ativos da instalação. O teste sintético de carregamento apenas exercita as formas dos tensores e os operadores.

## Gravações próprias

Crie um manifesto UTF-8, por exemplo `dados/avaliacao.json`. O texto abaixo apenas exemplifica o formato. Use a transcrição independente da gravação real, sem aproveitar a saída do modelo como referência.

```json
[
  {
    "idx": 1,
    "path": "clipe01.mp4",
    "reference": "a reunião começa amanhã de manhã",
    "language": "pt",
    "split": "test"
  }
]
```

Use um idioma e uma divisão por arquivo. Os caminhos são relativos ao manifesto. Para vários rostos, adicione a chave `target` com uma lista de quatro valores normalizados entre 0 e 1 na ordem esquerda, topo, largura e altura no primeiro quadro. Inicie cada clipe com o rosto visível. Um arquivo NPY uint8 em T × 88 × 88 ou T × 96 × 96 a 25 fps avalia apenas o reconhecedor e não passa pela triagem de imagem do vídeo completo.

```console
python -m bench.evaluate dados/avaliacao.json --profile balanced --out sem-lm.json
python -m bench.evaluate dados/avaliacao.json --profile balanced --lm --out com-lm.json
python -m bench.invariance dados/clipe01.mp4 --language pt --profile balanced --out independencia.json
python -m bench.stress dados/avaliacao.json --profile balanced --lm --out variacoes.json
```

O teste de independência exige uma hipótese não vazia e um único rosto inicial. O teste de degradação cria variantes temporárias, mede as diferenças e remove os arquivos. Confira se a faixa preta do teste realmente cobre a boca dos seus clipes. Ajuste em `bench/stress.py` se o enquadramento for diferente. O teste de perspectiva é sintético. Para medir ângulo real, registre tomadas de frente, a 30° e a 60° com frases equivalentes e avalie cada grupo separadamente. Preserve um grupo de falantes nunca usado para ajustes. Compare sempre com a taxa de abstenção e a contagem de palavras das referências.

## Reconstruir os recortes de avaliação em inglês

Com autorização de uso do LRS3 para pesquisa, obtenha as duas partes de [mattymchen/lrs3-test](https://huggingface.co/datasets/mattymchen/lrs3-test/tree/9c28ed4b7c87b720f030b5996ef6e7789d7f4a8a/data). O script confere SHA-256, seleciona `idx`, `video` e `label` e nunca solicita a coluna de áudio. O carregamento da referência fica separado da chamada ao modelo.

```console
python -m bench.prepare_lrs train-00000-of-00002-6d235766a16b101a.parquet dados --split dev
python -m bench.prepare_lrs train-00001-of-00002-a89b175a3b0aa629.parquet dados --split test
python -m bench.prepare_lrs train-00001-of-00002-a89b175a3b0aa629.parquet dados --split holdout
python -m bench.evaluate dados/test.json --profile fast --out fast.json
python -m bench.evaluate dados/test.json --profile balanced --out balanced.json
python -m bench.evaluate dados/test.json --profile max --out max.json
python -m bench.evaluate dados/holdout.json --profile fast --out extra-fast.json
python -m bench.evaluate dados/holdout.json --profile balanced --out extra-balanced.json
```

Os índices do conjunto de desenvolvimento são 0 a 5. Os grupos de medição são 661 a 760 e 761 a 960. Uma avaliação agregada deve somar as contagens e dividir pelo total de referência, sem tirar a média simples das taxas de cada divisão. Confirme o campo `models` nos JSONs. Sem os pesos completos, o perfil equilibrado em inglês volta ao INT8.

## Reconstruir os vídeos de desenvolvimento

Para uso de pesquisa autorizado, obtenha os arquivos `vsr_1.gif` e `vsr_2.gif` da [pasta doc dos autores](https://github.com/mpc001/Visual_Speech_Recognition_for_Multiple_Languages/tree/5e1405db0ae816509fb312f9a578724c2e0de0c7/doc) e coloque-os em `originais`. Só esta preparação requer FFmpeg do sistema no PATH. Usou-se a versão 7.1.6 para reconstruir os trechos. Todos os demais comandos de vídeo utilizam o binário de imageio-ffmpeg. As faixas de texto originais não são enviadas ao programa. A referência foi anotada no script a partir da linha de referência das demonstrações.

```console
python -m bench.prepare_demo originais exemplos
python -m bench.invariance exemplos/pt.mp4 --language pt --profile balanced --out inv-pt.json
python -m bench.invariance exemplos/en.mp4 --language en --profile fast --out inv-en.json
python -m bench.stress exemplos/pt.json --lm --out stress.json
python -m bench.evaluate exemplos/en.json --profile balanced --out en-demo.json
python -m tests.two_faces exemplos/pt.mp4 exemplos/en.mp4
python -m playwright install chromium
python -m tests.browser exemplos/pt.mp4
```

O último teste sobe uma instância temporária em 127.0.0.1 na porta 8767. Também aceita a variável `CHROMIUM` apontando para um executável compatível com Playwright e H.264. A automação requer o exemplo português ou um vídeo curto equivalente que produza texto. O teste compara o texto após edição, o JSON original, o reprocessamento e a limpeza da sessão. Resultados da avaliação detalhada incluem as referências e as transcrições. Mantenha-os em local privado.
