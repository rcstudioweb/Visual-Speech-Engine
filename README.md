# Visual Speech Engine 1.0

Leitura labial local para pesquisa individual e estudo privado. A aplicação abre no navegador e executa o reconhecimento no próprio computador. Use apenas gravações próprias ou autorizadas.

**Português é experimental.** O modelo reconhece português diretamente. Ainda não há validação representativa para o português brasileiro. Em inglês o perfil equilibrado foi o melhor no primeiro ensaio com 100 recortes. Nenhum texto gerado é prova de fala. O motor pode produzir frases convincentes e erradas.

## Instalar no Windows

1. Extraia o ZIP inteiro para uma pasta gravável, por exemplo `C:\VisualSpeech`. Evite pastas de sincronização automática se for trabalhar com gravações privadas.
2. Instale [Python 3.12 de 64 bits](https://www.python.org/downloads/windows/) com o launcher `py`. A versão 3.11 também serve. Não use Python da Microsoft Store se o comando só abrir a loja.
3. Execute **INSTALAR.bat**. O instalador cria um ambiente isolado, instala o PyTorch para CPU, baixa os pesos, confere o SHA-256 e roda um diagnóstico. A primeira instalação usa internet. Consulte [os termos dos componentes](docs/LICENCAS.md).
4. Execute **INICIAR.bat**. Abra [127.0.0.1:8765](http://127.0.0.1:8765) se a aba não abrir automaticamente. Mantenha o terminal aberto. Use Ctrl+C nele para sair.

Se preferir PowerShell, execute na pasta extraída.

```powershell
py -3.12 install.py
.\INICIAR.bat
```

Não é necessário instalar Node, ferramentas de compilação, FFmpeg do sistema ou uma API. Use Chrome ou Edge atualizado com reprodução de H.264.

## Opções e recursos

- **Instalação completa** inclui aproximadamente 1,59 GB de modelos, além das bibliotecas. Reserve cerca de 6 GB livres para instalação CPU e cache, mais espaço para o vídeo original temporário e a cópia sem áudio. A cópia pode superar o tamanho do original. Recomenda-se 8 GB de RAM ou mais. Não é um requisito mínimo medido.
- **Instalação reduzida** com `INSTALAR.bat --core` baixa aproximadamente 402 MB de modelos. Inclui português, detector e inglês leve. O português continua usando PyTorch. A busca ampliada em inglês requer o modelo completo.
- **NVIDIA** opcional com `INSTALAR.bat --cuda` instala a distribuição CUDA 12.8 do PyTorch em Windows ou Linux x64. Exige driver compatível e espaço extra. O detector e o ONNX leve continuam em CPU. CUDA não foi exercitada no ambiente de avaliação. Em placas AMD, Intel e Apple o app usa CPU.
- **Testes** com `INSTALAR.bat --test` incluem dependências extras. O navegador automatizado é instalado separadamente. Consulte [reprodução dos testes](docs/REPRODUZIR.md).
- **Linux x64 e macOS Apple Silicon** com Python 3.11 ou 3.12. No terminal, rode `sh instalar.sh` e depois `sh iniciar.sh`. Linux precisa de venv, glibc compatível com os pacotes, bibliotecas de OpenGL e possivelmente PortAudio para a importação de uma dependência transitiva do MediaPipe. No macOS, os pacotes fixados do OpenCV requerem macOS 15 ou superior. Mac Intel e Linux ARM não estão cobertos pelo conjunto de versões.
- A instalação e os testes de execução ocorreram em Linux x64. Para Windows x64 com Python 3.12, foi verificada a resolução dos pacotes pelo pip. A execução nativa em Windows e macOS não foi testada.

## Fazer uma leitura

1. Arraste um MP4, MOV, MKV, WebM ou AVI. O arquivo vai para o servidor local. Aguarde a criação da cópia muda e a localização dos rostos. O player só recebe essa cópia.
2. Escolha o idioma falado. O app não traduz nem adivinha o idioma. Mantenha **Automático** na primeira análise.
3. Use o vídeo todo ou marque início e fim em segundos. Também dá para mover o player e usar **Marcar início** e **Marcar fim**. Comece quando a boca já estiver visível. Para voltar à seleção, use **Buscar no início**.
4. Com um rosto, a seleção é automática. Com vários, clique no retângulo numerado da pessoa. Se o vídeo mudar de câmera ou a pessoa sumir, volte a selecionar o rosto em outro intervalo.
5. Clique em **Analisar vídeo**. A fila usa um trabalho por vez. O tempo restante é uma estimativa. O cancelamento pode esperar o fim da inferência do trecho atual.
6. Clique no horário para voltar ao trecho. A caixa laranja acompanha a região usada na análise. Expanda os detalhes para ver o recorte central, as leituras e as limitações. Palavras sublinhadas divergem entre hipóteses.
7. Use **Editar** para corrigir ou clique numa alternativa. É possível restaurar o original pelo editor. Para tentar outro perfil no mesmo trecho, mude o perfil e clique em **Reprocessar**. Um trecho menor que 0,4 s precisa ser analisado com um intervalo maior.
8. **Exportar** oferece TXT, JSON, SRT e VTT. O JSON guarda a hipótese inicial, a saída CTC, as alternativas, a edição e o resultado final, sem as imagens. TXT e legendas trazem a edição atual. Os tempos são por trecho na linha do tempo normalizada a partir de zero.
9. Use **Apagar sessão**. Isso não apaga a gravação original nem os arquivos que você já exportou. Não há histórico ou salvamento automático de edições. Exporte antes de fechar ou recarregar.

### Como interpretar o resultado

| Estado | Leitura recomendada |
|---|---|
| Hipótese | Existe uma leitura possível. O detector não identificou um motivo específico de alerta. |
| Incerto | Há discordância, limitação de imagem ou uso de português experimental. Confira o trecho. |
| Ilegível | O sistema se absteve. Isso também pode ocorrer em silêncio ou quando o rosto sai de cena. |
| Editado | O texto foi modificado manualmente. O JSON preserva a origem. |

**Reordenar hipóteses em português** usa um Transformer textual só para escolher entre sequências já geradas pelo modelo visual. Deixe desligado para a primeira leitura. Compare as duas versões nos detalhes. O decodificador de atenção já aprende padrões de linguagem, inclusive quando o auxiliar está desligado.

Para obter imagens mais úteis, grave de frente, com luz uniforme, a boca bem visível e 25 ou 30 fps reais. Prefira o arquivo original a uma cópia recomprimida. Evite legendas sobre o rosto, transições e movimentos bruscos. Se o recorte incluir um texto sobre a boca, descarte o trecho. Não use a saída para atribuir declarações ou tomar decisões sensíveis.

## Diagnóstico, configuração e manutenção

Execute **DIAGNOSTICO.bat**. A verificação sintética confirma que os modelos executam, sem medir precisão. Os comandos abaixo usam a pasta do projeto no PowerShell. Em Linux e macOS, substitua o executável por `.venv/bin/python`.

```powershell
.\.venv\Scripts\python.exe models.py check
.\.venv\Scripts\python.exe models.py all
.\.venv\Scripts\python.exe diagnose.py --smoke
```

Para baixar só um componente, use `models.py pt`, `en`, `lm` ou `full`. Se o provedor recusar o download ou responder com HTML, o instalador mostra o endereço. Tente novamente ou baixe o arquivo oficial indicado em [fontes](docs/LICENCAS.md), salve em `models` com o nome exato, sem extrair os ZIPs dos pesos, e rode `models.py check`. Um hash diferente é rejeitado. O instalador preserva os arquivos já verificados.

Se faltar uma DLL no Windows, confirme Python x64 e o Microsoft Visual C++ Redistributable x64. Se o servidor indicar porta ocupada ou for necessário reduzir carga, configure apenas a sessão atual do terminal.

```powershell
$env:VSE_PORT="8877"
$env:VSE_DEVICE="cpu"
$env:VSE_THREADS="2"
.\INICIAR.bat
```

A configuração padrão usa loopback na porta 8765 e até quatro threads na inferência. `VSE_NO_BROWSER=1` desliga a abertura automática. Para atualizar, extraia a próxima versão em pasta separada, copie apenas os pesos desejados e execute de novo o instalador. Não misture arquivos de versões diferentes. Para remover, pare o servidor e exclua a pasta. Em queda abrupta, verifique pastas temporárias `visualspeech-*` do usuário e remova somente as de servidores já encerrados.

## Documentos

- [Arquitetura e comparação de alternativas](docs/ARQUITETURA.md)
- [Relatório de validação](docs/RESULTADOS.md)
- [Testes e avaliação com gravações próprias](docs/REPRODUZIR.md)
- [Pesos, licenças e referências](docs/LICENCAS.md)
