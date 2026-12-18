# Ready to Post

[Read in English](README.md)

Confira um vídeo no computador antes de postar no **TikTok**, **Instagram Reels** ou **YouTube Shorts**. Arraste um arquivo para ver os dados técnicos e entender o resultado de cada plataforma. O Ready to Post não pede conta, não faz upload e não altera o original.

## Prévia

![Ready to Post mostrando os resultados de um vídeo sintético](docs/preview.png)

## Rodar no Linux Mint

Extraia o ZIP (ou abra o repositório local) e rode os comandos **na pasta que contém `requirements.txt`**:

```bash
sudo apt install ffmpeg python3-venv
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m tanoformato.app
```

Use **Python 3.10 ou mais recente**. A instalação das dependências precisa de internet; a análise não. Para abrir outra vez, rode apenas o último comando. Se quiser abrir direto com um vídeo, passe o caminho depois do nome do módulo:

```bash
.venv/bin/python -m tanoformato.app "exemplos/exemplo-vertical-45s.mp4"
```

O app abre em inglês por padrão. Selecione **Português (Brasil)** no seletor de idioma. Se o FFmpeg não for encontrado, confira se `ffprobe -version` e `ffmpeg -version` funcionam no terminal.

## Como ler o resultado

- **Arquivo:** duração, resolução, proporção, FPS, codecs e presença de faixa de áudio. Ter uma faixa não significa que o áudio esteja audível nem que você tenha direito de usar o conteúdo.
- **Teste de decodificação:** verificação opcional para saber se o FFmpeg lê até o fim as faixas selecionadas. Pode demorar mais com arquivos grandes. Não avalia qualidade visual, edição, sincronização labial ou o processamento do upload pela plataforma.
- **TikTok:** o cartão verifica a duração para o **Creator Rewards**, não se o vídeo pode ser postado. As fontes oficiais descrevem o limite de **60 segundos exatos** de formas diferentes, então o app sinaliza esse caso.
- **Instagram Reels:** **9:16** é uma recomendação. Acima de **3 minutos**, o cartão mostra um aviso sobre recomendação para novos públicos, sem declarar falha de postagem ou monetização. A publicação via API tem especificações próprias.
- **YouTube Shorts:** vídeos quadrados ou verticais de até **3 minutos** passam na checagem básica de formato para novos envios. Para Shorts acima de um minuto, o app explica o efeito de uma reivindicação ativa de **Content ID**, mas não detecta reivindicações. **MP4/H.264** é uma recomendação, não o único formato aceito.

**Passar nas checagens não aprova a monetização.** A plataforma considera as regras em vigor, sua conta e participação no programa, o conteúdo, os direitos e eventuais análises ou reivindicações. Confirme no painel da plataforma.

### Fontes das regras

Consultadas em **18/12/2026**. Os critérios podem mudar.

- TikTok: [Ajuda do Creator Rewards em português](https://support.tiktok.com/pt_BR/business-and-creator/creator-rewards-program/how-is-the-creator-rewards-program-different-from-the-tiktok-creator-fund) e [regra de duração na ajuda em inglês sobre o antigo Fundo](https://support.tiktok.com/en/business-and-creator/tiktok-creator-fund-us/who-is-eligible-us).
- Instagram: [orientações para Reels](https://www.facebook.com/business/learn/lessons/create-fb-ig-reels), [duração e recomendação](https://srt.facebook.com/help/instagram/2720958398006062), [especificações de publicação pela API](https://developers.facebook.com/documentation/instagram-platform/instagram-graph-api/reference/ig-user/media#reels-specs) e [presentes e Painel Profissional](https://about.fb.com/news/2023/02/earn-money-on-instagram-with-gifts/).
- YouTube: [Shorts de até três minutos](https://support.google.com/youtube/answer/15424877?hl=pt-BR), [monetização de Shorts](https://support.google.com/youtube/answer/12504220?hl=pt-BR) e [codificação recomendada](https://support.google.com/youtube/answer/1722171?hl=pt-BR).

## Testar com a amostra

Abra o vídeo sintético incluído, [`exemplos/exemplo-vertical-45s.mp4`](exemplos/exemplo-vertical-45s.mp4). O app deve mostrar **45 segundos**, **9:16** e uma faixa de áudio. O vídeo passa na checagem de formato de Shorts e fica abaixo da duração do Creator Rewards. O teste de decodificação deve terminar sem erro. A amostra testa o funcionamento local, não uma publicação de verdade.

## Licença

O código do Ready to Post usa a [licença MIT](LICENSE). Qt for Python e FFmpeg são dependências separadas, com licenças próprias.
