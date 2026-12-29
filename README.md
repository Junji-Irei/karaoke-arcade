<p align="center">
  <img src="assets/logo.png" alt="Karaoke Arcade" width="420">
</p>

<p align="center">
  Karaokê para Windows que toca os seus próprios vídeos, sem internet, com cara de fliperama.
</p>

![Menu do Karaoke Arcade](docs/menu.png)

*Os nomes de músicas e artistas da imagem são fictícios.*

## Por que existe

O Karaoke Arcade nasceu para animar festas em lugares afastados, onde não dá
para contar com internet. Basta um computador, uma pasta de vídeos e alguém
com vontade de cantar.

A ideia central é ser rápido entre uma música e outra: quando alguém termina,
a próxima pessoa digita o nome da música e aperta Enter.

## O que ele faz

- **Funciona sem internet:** as músicas são os vídeos da sua pasta.
- **Prévia:** toca 25 segundos a partir do meio da música, para reconhecer
  antes de escolher.
- **Ajuste de tom:** até 6 semitons para cima ou para baixo, com a música
  tocando e sem mudar a velocidade.
- **Busca sem acento:** "ultima" encontra "Última".
- **Categorias:** cada subpasta vira uma categoria.
- **Tela cheia limpa:** os controles somem com o mouse parado, e uma linha fina
  mostra quanto da música já passou.
- **Comemoração:** quem canta até o fim ganha uma frase e uma chuva de
  confetes.

![Comemoração no fim da música](docs/comemoracao.gif)

## Como rodar

Você precisa de:

- Windows
- [Python 3.11](https://www.python.org/downloads/) de 64 bits
- [VLC 3](https://www.videolan.org/vlc/) de 64 bits, instalado

No PowerShell, dentro da pasta do projeto:

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe main.py
```

A internet só é necessária nessa instalação.

### Onde colocar as músicas

Coloque os vídeos na pasta `videos`, criada na primeira vez que o app abre, ou
clique em **ESCOLHER PASTA**. As subpastas viram categorias:

```
videos/
├── MPB/
│   └── Artista - Música.mp4
└── Rock/
    └── Banda - Outra música.mkv
```

Formatos aceitos: MP4, MKV, AVI, MOV, WMV, WEBM, MPEG, MPG e M4V.

O projeto não inclui músicas nem vídeos.

## Versão portátil

Dá para gerar uma pasta feita para rodar em Windows 10 ou 11 de 64 bits, sem
instalar nada, nem Python nem VLC:

```powershell
.venv\Scripts\python.exe -m pip install pyinstaller==6.22.3
.venv\Scripts\python.exe -m PyInstaller --distpath dist_portatil KaraokeArcade.spec
```

Copie a pasta `dist_portatil\KaraokeArcade` inteira e abra o
`KaraokeArcade.exe`. As músicas ficam na pasta `videos`, ao lado dele.

Gerar de novo apaga a pasta anterior, inclusive os vídeos que estiverem nela.

## Atalhos

| Ação | Como fazer |
|---|---|
| Procurar | Digitar o nome |
| Ouvir a prévia | <kbd>↑</kbd> <kbd>↓</kbd> ou um clique |
| Cantar | <kbd>Enter</kbd> ou dois cliques |
| Voltar ao menu com a música tocando | <kbd>Esc</kbd> |
| Mostrar os controles na tela cheia | Mexer o mouse |
| Pular a comemoração | Qualquer tecla ou clique |

## Por dentro

Feito em Python, com [PySide6](https://doc.qt.io/qtforpython-6/) na interface e
[python-vlc](https://github.com/oaubert/python-vlc) na reprodução.

| Arquivo | Papel |
|---|---|
| `main.py` | Janela, biblioteca de músicas e reprodução |
| `theme.py` | Cores, ícones, fundos e estilos |
| `pitch.py` | Ajuste de tom |
| `celebration.py` | Frases e confetes |
| `tests/` | Testes automatizados |

Alguns desafios resolvidos no caminho:

- **Mudar o tom com a música tocando:** o VLC tem um filtro para isso, mas a
  biblioteca pública dele não o expõe. O app conversa direto com a parte
  interna do VLC 3 para ligá-lo.
- **Travamento no fim da música:** ao fechar o vídeo, o VLC esperava uma
  resposta da janela, enquanto a janela esperava o VLC terminar. Agora ele para
  em outra thread, e a janela continua respondendo.
- **Confetes:** são desenhados pelo próprio app, com gravidade, resistência do
  ar e quique, sem nenhum vídeo pronto.

### Testes

```powershell
.venv\Scripts\python.exe -m unittest
```

São 78 testes, que usam o VLC de verdade com pequenos vídeos gerados na hora.
A suíte leva cerca de dois minutos.

## Limitações

- Só funciona no Windows.
- O ajuste de tom depende do VLC 3 e pode precisar de mudanças no VLC 4.
- Ainda não há uma versão pronta para baixar.
- Não dá nota para quem canta.
