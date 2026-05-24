# PerfectControl

Sistema local/offline de controle de gastos e recebimentos para a PerfectLisa Pintura Eletrostatica.

## Como executar

Opcoes:

1. Dê duplo clique em `run.bat`
2. Ou execute no terminal:

```powershell
python app.py
```

## Dados

O sistema cria os dados localmente em:

- `data/perfectcontrol.db`

Os backups ficam em:

- `backups/`

## Primeiro acesso

Ao abrir pela primeira vez, o sistema pede uma senha numerica com no minimo 4 digitos.

Se a senha for digitada incorretamente 3 vezes, a recuperacao sera liberada.

Senha de recuperacao padrao:

```text
gabrielli
```

## Funcionalidades implementadas

- Splash screen
- Criacao de senha e login
- Recuperacao de senha
- Cadastro de categorias com campos dinamicos
- Cadastro de clientes
- Cadastro de entradas
- Cadastro de gastos
- Visualizacao por categoria, cliente e gastos totais
- Exportacao simples em PDF
- Cadastro de funcionarios
- Controle de vales
- Backup local
- Recuperacao de backup
- Dashboard com cards, graficos e ultimos lancamentos

