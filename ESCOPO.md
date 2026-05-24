# PerfectControl - Escopo do Sistema

Software de controle de gastos e recebimentos para a PerfectLisa Pintura Eletrostatica.

## Conceito Visual

O conceito visual aprovado do sistema esta registrado em `CONCEITO_VISUAL.md`.

Referencia principal:

- `ChatGPT Image 16 de mai. de 2026, 17_39_14.png`

Todas as telas devem seguir a identidade visual definida nesse arquivo: tema escuro, layout administrativo, destaques em roxo, cards financeiros, barra lateral fixa, graficos, tabelas e modais no mesmo padrao visual.

## Objetivo Geral

O PerfectControl tem como objetivo registrar, organizar e consultar gastos, recebimentos, clientes, funcionarios, vales e backups da empresa, funcionando localmente no computador e sem necessidade de internet.

## Mensagens do Sistema

O sistema deve exibir mensagens de confirmacao e aviso para acoes importantes:

- Salvar
- Editar
- Excluir

Exemplos:

- "Registro salvo com sucesso"
- "Registro editado com sucesso"
- "Registro excluido com sucesso"
- "Deseja realmente excluir este registro?"

Todas as mensagens devem abrir em pequenas caixas de dialogo, box ou modal, contendo um botao "OK" para fechar.

## 0. Splash Screen

Tela exibida ao iniciar o sistema.

Caracteristicas:

- Exibir nome do programa
- Fundo com identidade visual da PerfectLisa
- Texto de carregamento: "Loading... Carregando o Software..."
- Tempo de exibicao entre 2 e 4 segundos

Objetivos:

- Dar aparencia profissional ao sistema
- Simular carregamento do sistema

## Controle de Acesso

O sistema deve possuir protecao por senha.

Primeiro uso:

- O usuario deve criar uma senha numerica
- A senha deve possuir no minimo 4 digitos

Login:

- O sistema solicita a senha ao abrir
- A senha deve ser digitada para acessar o sistema

Tentativas incorretas:

- Apos 3 tentativas erradas consecutivas, o sistema deve liberar redefinicao de senha

Recuperacao de senha:

- O sistema solicita uma senha de recuperacao
- Senha de recuperacao padrao: `gabrielli`
- Apos informar a senha corretamente, o usuario pode cadastrar uma nova senha numerica

## 1. Categorias

O sistema deve permitir cadastro de categorias personalizadas.

Objetivo:

- Permitir que cada categoria defina quais campos aparecem no lancamento de um gasto

Exemplos de categorias:

- Agua
- Caixa de tinta
- Bobina de plastico
- Prestacao de servico

Funcoes:

- Salvar categoria
- Editar categoria
- Excluir categoria
- Pesquisar categoria

Campos que podem ser ativados por categoria:

- Data
- Valor
- Cor
- Peso
- Metro cubico
- kWh
- Nome do prestador
- Descricao

Regras:

- Cada categoria pode ter uma combinacao propria de campos
- Nao sera possivel excluir uma categoria que possua gastos vinculados
- Ao tentar excluir uma categoria vinculada, o sistema deve avisar que existem gastos relacionados

Exemplos de configuracao:

- Agua: Data, Valor, Descricao
- Caixa de tinta: Data, Valor, Cor, Peso, Descricao
- Bobina de plastico: Data, Valor, Peso, Descricao
- Prestacao de servico: Data, Valor, Nome do prestador, Descricao

Na tela de gastos, ao selecionar uma categoria, o sistema deve mostrar apenas os campos vinculados a ela.

## 2. Cadastro de Clientes

Tela simples para cadastro de clientes.

Campo:

- Nome do cliente ou empresa

Funcoes:

- Salvar cliente
- Editar cliente
- Excluir cliente
- Pesquisar cliente

Regra de seguranca:

- Nao sera possivel excluir um cliente que possua entradas ou pagamentos vinculados ao seu nome
- O sistema deve avisar que existem registros financeiros vinculados ao cliente antes de bloquear a exclusao

## 3. Entradas

Tela responsavel pelo registro de recebimentos financeiros.

Campos:

- Cliente com autocomplete baseado nos clientes cadastrados
- Data
- Valor
- Descricao
- Forma de pagamento

Formas de pagamento:

- Pix
- Credito
- Debito
- Boleto
- Dinheiro
- Cheque
- Duplicata

Funcoes:

- Cadastrar entradas
- Editar entradas
- Excluir entradas
- Pesquisar entradas

Objetivo:

- Registrar todos os valores que entram na empresa de forma simples e organizada

## 4. Gastos

Tela responsavel pelo lancamento de gastos da empresa.

Funcionamento:

- O usuario seleciona uma categoria cadastrada para incluir o gasto
- O campo de categoria deve ter autocomplete
- Todos os campos possiveis podem aparecer na tela de gastos conforme a categoria
- O preenchimento dos campos e opcional conforme a necessidade do usuario
- A categoria selecionada organiza o gasto, sem obrigar o preenchimento de todos os campos
- O campo de data deve vir automaticamente com a data atual do sistema
- A data pode ser alterada manualmente

Funcoes:

- Salvar gasto
- Editar gasto
- Excluir gasto
- Pesquisar gasto

## 5. Visualizacao de Gastos

Tela destinada a consulta e analise dos gastos cadastrados.

A visualizacao deve ser separada em tres abas:

- Categorias
- Clientes
- Gastos Totais

### 5.1 Aba Categorias

Responsavel pela visualizacao de gastos por categoria.

Filtros:

- Campo com todas as categorias cadastradas
- Selecao por mes
- Selecao por ano

Funcionamento:

- O usuario seleciona uma categoria e o mes ou ano desejado
- O usuario clica em "Buscar"
- O sistema exibe somente os gastos vinculados a categoria no periodo selecionado

Informacoes exibidas:

- Todos os dados dos gastos da categoria
- Data
- Valor
- Descricao
- Forma de pagamento
- Campos adicionais utilizados

Totais automaticos:

- Total de gastos do mes selecionado
- Total de gastos do ano selecionado
- Soma geral dos registros filtrados

Exportacao PDF:

- Apos a busca, deve existir o botao "Baixar em PDF"
- O usuario pode escolher a pasta onde o PDF sera salvo
- O sistema deve memorizar a ultima pasta selecionada
- Nas proximas exportacoes, a mesma pasta deve aparecer automaticamente

### 5.2 Aba Clientes

Responsavel pela visualizacao de recebimentos por cliente.

Filtros:

- Campo com todos os clientes cadastrados
- Selecao por mes
- Selecao por ano

Funcionamento:

- O usuario seleciona um cliente e o mes ou ano desejado
- O usuario clica em "Buscar"
- O sistema exibe somente os recebimentos vinculados ao cliente no periodo selecionado

Informacoes exibidas:

- Todos os dados dos recebimentos do cliente
- Data
- Valor
- Descricao
- Forma de pagamento

Totais automaticos:

- Total recebido no mes selecionado
- Total recebido no ano selecionado
- Soma geral dos registros filtrados

Exportacao PDF:

- Apos a busca, deve existir o botao "Baixar em PDF"
- O usuario pode escolher a pasta onde o PDF sera salvo
- O sistema deve memorizar a ultima pasta selecionada
- Nas proximas exportacoes, a mesma pasta deve aparecer automaticamente

### 5.3 Aba Gastos Totais

Responsavel pela visualizacao completa de todos os gastos cadastrados.

Filtros:

- Selecao por mes
- Selecao por ano

Funcionamento:

- O usuario seleciona o mes ou ano desejado
- O usuario clica em "Buscar"
- O sistema retorna todos os gastos de todas as categorias dentro do periodo selecionado

Informacoes exibidas:

- Categoria
- Data
- Valor
- Descricao
- Forma de pagamento
- Todos os campos adicionais utilizados nos gastos

Totais automaticos:

- Total geral de gastos do mes selecionado
- Total geral de gastos do ano selecionado
- Soma dos valores exibidos
- Totais dos campos numericos utilizados

Exportacao PDF:

- Apos a busca, deve existir o botao "Baixar em PDF"
- O usuario pode escolher a pasta onde o PDF sera salvo
- O sistema deve memorizar a ultima pasta selecionada
- Nas proximas exportacoes, a mesma pasta deve aparecer automaticamente

## 6. Funcionarios

O sistema deve possuir uma aba especifica para gerenciamento de funcionarios.

A aba Funcionarios deve ser dividida em duas abas secundarias:

- Cadastrar Funcionario
- Vale

### 6.1 Cadastrar Funcionario

Campos:

- Nome do funcionario
- Pix do funcionario

Funcoes:

- Salvar funcionario
- Editar funcionario
- Excluir funcionario
- Pesquisar funcionario

Objetivo:

- Cadastrar funcionarios e armazenar a chave Pix para pagamentos e controle interno

### 6.2 Vale

Responsavel pelo controle de emprestimos e adiantamentos realizados aos funcionarios.

Campos:

- Funcionario
- Data
- Valor

Funcoes:

- Incluir
- Abater
- Editar
- Visualizar
- Excluir
- Baixar em PDF

Funcionamento:

- Incluir adiciona um novo valor ao vale do funcionario
- Abater desconta um valor do saldo do vale
- Editar altera um lancamento existente
- Visualizar exibe todas as transacoes realizadas e suas datas
- Baixar em PDF gera um relatorio em PDF das transacoes visualizadas
- Excluir remove um lancamento

Objetivo:

- Permitir controle completo dos vales e emprestimos realizados aos funcionarios

## 7. Armazenamento de Dados e Backup

O sistema deve salvar todos os dados localmente no computador onde for instalado.

Armazenamento local:

- Todos os dados devem permanecer salvos mesmo apos fechar o sistema
- As informacoes devem ser armazenadas em banco de dados local
- O sistema deve funcionar sem internet

Backup automatico:

- O backup deve ser criado automaticamente
- Os arquivos de backup devem conter todos os dados do sistema
- O sistema deve manter os backups salvos em uma pasta especifica

Recuperar backup:

- O sistema deve possuir um botao chamado "Recuperar Backup"
- O usuario pode selecionar a pasta ou arquivo de backup salvo anteriormente
- O sistema deve restaurar automaticamente todos os dados
- Apos a recuperacao, o sistema deve voltar com todas as informacoes anteriores

Exemplo de uso:

- Salvar backup em pasta externa
- Instalar o PerfectControl em outro computador
- Clicar em "Recuperar Backup"
- Selecionar o backup salvo
- Restaurar todos os dados automaticamente

## Requisitos Nao Funcionais

- Funcionamento offline
- Banco de dados local
- Interface simples e profissional
- Protecao por senha numerica
- Mensagens de confirmacao para acoes importantes
- Exportacao de relatorios em PDF
- Backup automatico e recuperacao manual

## MVP Recomendado

Primeira versao funcional:

- Splash screen
- Criacao de senha no primeiro uso
- Login
- Cadastro de categorias com campos dinamicos
- Cadastro de clientes
- Cadastro de entradas
- Cadastro de gastos
- Visualizacao basica por categoria, cliente e gastos totais
- Cadastro de funcionarios
- Controle de vale
- Backup local
- Recuperacao de backup
- Mensagens de confirmacao
