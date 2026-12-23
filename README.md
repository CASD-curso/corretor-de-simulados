# Corretor de Simulados

Corrige cartões-resposta escaneados. O programa lê a inscrição e as respostas de
cada aluno e gera uma planilha com as notas e a análise estatística da prova.

Feito para os simulados do CASD, no template de gabarito atualmente empregado para
o CASDinho.

## Como usar (Google Colab)

Você precisa de acesso ao Drive Compartilhado do CASD. Não é preciso saber
programar.

1. **Suba os cartões** (`.tif` ou `.tiff`) nesta pasta do Drive:

   Drives compartilhados → Departamentos Externos → Financeiro & Jurídico →
   CORRETOR DE SIMULADOS → data → **entrada**

   Deixe ali só os cartões da prova que vai corrigir.
2. **Abra o `Corretor_Simulados.ipynb`** no Colab, de preferência com GPU T4. Para
   conectar: Ambiente de execução → Alterar o tipo de ambiente de execução → GPU
   T4 → Salvar.
3. **Rode as células na ordem:**

| Célula | O que faz |
|---|---|
| 1 | Conecta o Drive, baixa o código e mostra o caminho das pastas |
| 2 | Copia os cartões. Confira se a quantidade identificada pelo sistema é igual à que você pôs na pasta |
| 3 | Recebe o nome do simulado, o modelo da prova e o gabarito |
| 4 | Processa os cartões |
| 4.5 e 4.6 | Revisão manual, opcional e recomendada: gera uma planilha a ser confirmada pelo usuário |
| 5 | Gera a planilha final, com as correções da revisão, e salva em `data/resultados`, no Drive |

**Questão anulada:** escreva `X` no lugar da letra no gabarito. Ela vale ponto
para todos.

### Prova diferente do padrão

Os modelos prontos são **CASDINHO** (50 questões) e **SEMI** (60). Para outra
quantidade de questões ou outra divisão de matérias, escolha **PERSONALIZAR** na
célula 3 e rode a célula. Preencha os campos que aparecem e clique em
**Registrar**:

- **Número de questões:** de 1 a 60.
- **Matérias:** por faixa ou por questão. Exemplo:
  `Portugues: 1-15; Matematica: 16-25, 28, 30; Historia: 26, 27, 29`

### Revisão manual

A célula 4.5 baixa uma planilha com tudo o que o programa não conseguiu ler com
segurança:

- **Aba Correção:** uma linha por dúvida (questão em branco, dupla marcação,
  dígito da inscrição), com a imagem das bolhas ao lado. Escreva a resposta certa
  na coluna `Corrigido`.
- **Aba Checkup:** resumo do lote, folhas que não puderam ser lidas e inscrições
  repetidas.

Depois, suba a planilha preenchida na célula 4.6. Se rodar a célula 4 de novo,
suba a revisão outra vez.

## A planilha final

| Aba | Conteúdo |
|---|---|
| Resultados Brutos | Inscrição e resposta lida em cada questão |
| Estatísticas por Aluno | Acertos por matéria e nota final |
| Relatório Sintético dos Testes | Por questão: percentual de cada alternativa, acerto no total e nos grupos superior e inferior de 27%, e ponto bisserial |
| Falhas de Leitura | Folhas que não puderam ser processadas |

Em vermelho, no Relatório Sintético, fica a alternativa errada mais marcada que a
certa: sinal de questão ambígua ou de gabarito errado.

Códigos das respostas: `BRANCOM` (em branco) e `MULTM` (mais de uma marcada) são
leitura automática. Sem o `M` final, foram confirmados por uma pessoa na revisão.

## Dados de aluno

Os cartões e as planilhas contêm o número de inscrição dos alunos.

- **No repositório:** tudo isso fica em `data/`, que o git ignora por inteiro. Não
  abra exceções.
- **Antes de qualquer push:** rode `python scripts/conferir_publicacao.py`, que
  acusa scans e planilhas prestes a ser publicados.

## Como funciona

1. **Alinhamento:** encontra os quadrados pretos dos cantos e coloca a folha em um
   tamanho fixo. Com só três cantos visíveis, calcula o quarto.
2. **Correção de posição:** localiza as bolhas impressas, desentorta a folha que
   torceu no scanner e gira a que está de cabeça para baixo.
3. **Recorte:** separa cada bolha em uma imagem de 32×32 pixels.
4. **Leitura:** uma rede neural pequena (2.621 parâmetros) diz se cada bolha está
   marcada ou vazia.
5. **Decisão:** compara as bolhas da questão e define a letra, em branco ou dupla
   marcação.
6. **Relatório:** cruza as respostas com o gabarito e calcula notas e estatísticas.

## Limitações conhecidas

- **Precisão medida:** em 200 questões que a rede nunca tinha visto, todas foram
  lidas corretamente. É uma amostra pequena, por isso a revisão manual continua
  recomendada.
- **Marcação muito fraca** pode ser lida como em branco. Ela aparece na revisão.
- **Folha torta:** testado com giros de até 4°, em pé ou de cabeça para baixo.
  Folha deitada (90°) não é corrigida.
- **Inscrição:** vale a bolha pintada, não o número escrito à mão.
- **Folha com menos de três cantos visíveis** não é lida. Ela aparece na aba
  Checkup da revisão e em Falhas de Leitura.

## Para quem vai manter o projeto

### Estrutura

```
Corretor_Simulados.ipynb   notebook usado pelo operador
corretor/
  config.py                provas, matérias, regras de nota e limiares
  prova_variavel.py        opção PERSONALIZAR
  visao/                   alinhamento, correção de posição e recorte
  rede/                    arquitetura da rede neural
  inferencia/              leitura das bolhas e decisão da resposta
  revisao/                 planilha de revisão manual
  relatorio/               planilha final
  treino/                  treino e avaliação da rede
pesos/                     pesos treinados da rede
dataset/                   recortes de bolha rotulados para treino
scripts/                   execução sem Colab e conferência antes do push
data/                      cartões e resultados (ignorada pelo git)
```

### Cadastrar uma prova nova

Para uma aplicação única, use PERSONALIZAR. Para uma prova que vai se repetir na
mesma folha:

1. Em `corretor/config.py`, copie a entrada `SEMI` ou `CASDINHO` dentro de
   `CONFIG_SIMULADOS` e ajuste questões e matérias.
2. Na célula 3 do notebook, inclua o nome na lista `simulado_selecionado` e a
   quantidade de letras em `esperado`.

Uma folha com outro desenho exige medir de novo a posição das bolhas
(`GRADE_RESPOSTAS` e `GRADE_INSCRICAO`).

### Alterar o código

O Colab baixa sempre a `main`: o que entra nela vale para todos na hora. Trabalhe
em uma branch e só junte depois de testar.

```bash
git checkout -b minha-mudanca
# edite e teste
python scripts/conferir_publicacao.py
git add -A
git commit -m "O que mudou"
git push -u origin minha-mudanca
```

O envio usa a sua própria conta do GitHub, com acesso ao repositório. Se for
pedido um token, crie um em *Settings → Developer settings → Fine-grained tokens*,
restrito a este repositório. Nunca o compartilhe nem o escreva no notebook.

### Treinar a rede de novo

`python -m corretor.treino.treinar` grava em `pesos/cnn_bolhas_candidato.pth`,
nunca no modelo em uso. Compare os dois antes de substituir
`pesos/cnn_bolhas.pth`. O método de avaliação está em
[docs/metodologia_teste_acuracia_bolhas.md](docs/metodologia_teste_acuracia_bolhas.md).

### Rodar sem o Colab

> Esta funcionalidade existe em parte, mas foi descontinuada. Recomenda-se usar o
> Colab.

```bash
pip install -r requirements.txt
python scripts/rodar_correcao.py
```

Coloque os cartões em `data/entrada` e crie em `data/` os arquivos
`simulado_ativo.txt` (CASDINHO ou SEMI), `gabarito_atual.txt` (só as letras) e
`nome_simulado.txt`.

## Autores

Menage T29 e Fóton T26.

## Licença

MIT. Ver o arquivo [LICENSE](LICENSE).
