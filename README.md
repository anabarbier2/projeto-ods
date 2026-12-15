# Observatório ODS — primeira versão (SQLite)

Esta versão usa **Flask como framework da aplicação (a ser desenvolvido na próxima etapa)** e, nesta etapa de preparação dos dados, **SQLite + SQLAlchemy + Pandas**. O importador atual importa somente `Dados_IDSC-BR_2026.xlsx`; ainda não consulta DATASUS nem IBGE.

## 1. Estrutura

```text
observatorio_ods/
├── dados/
│   ├── Dados_IDSC-BR_2026.xlsx
│   └── observatorio_ods.db       # criado automaticamente
├── database/
│   ├── __init__.py
│   ├── conexao.py
│   └── modelos.py
├── scripts/
│   ├── __init__.py
│   └── importar_idsc.py
├── .env.example
├── .gitignore
├── requirements.txt
└── run.py
```

## 2. Requisitos

- Python 3.10 ou superior.
- Não é necessário instalar PostgreSQL, pgAdmin ou outro servidor de banco.
- O SQLite já é disponibilizado pela instalação padrão do Python.

## 3. Preparar o ambiente no Windows / PowerShell

Abra o terminal na pasta que contém `run.py` e `requirements.txt`.

Se ainda não criou um ambiente virtual nessa pasta:

```powershell
py -m venv .venv
```

Instale as dependências usando o Python do ambiente virtual. Se ativar o ambiente no PowerShell estiver bloqueado, este comando funciona sem ativação:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Se o ambiente virtual já estiver na pasta externa `observatorio_ods_primeira_versao`, como no primeiro setup, use:

```powershell
..\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## 4. Configurar o banco

Copie `.env.example` para `.env`:

```powershell
Copy-Item .env.example .env
```

O conteúdo padrão é:

```env
DATABASE_URL=sqlite:///dados/observatorio_ods.db
IDSC_FILE=dados/Dados_IDSC-BR_2026.xlsx
```

Não há usuário, senha, porta ou serviço para configurar. O arquivo `dados/observatorio_ods.db` será criado automaticamente quando as tabelas forem criadas.

## 5. Colocar a planilha

Crie a pasta `dados` caso ela ainda não exista e copie para ela o arquivo `Dados_IDSC-BR_2026.xlsx`.

O caminho final deve ser:

`dados/Dados_IDSC-BR_2026.xlsx`

## 6. Testar a conexão

Com o ambiente virtual na pasta externa (situação do primeiro setup), execute:

```powershell
..\.venv\Scripts\python.exe run.py teste
```

Se o ambiente virtual estiver dentro da pasta do projeto, use:

```powershell
.\.venv\Scripts\python.exe run.py teste
```

O terminal deve mostrar a versão do SQLite e o caminho do arquivo `.db`.

## 7. Criar as tabelas

Use o mesmo caminho do Python do ambiente virtual:

```powershell
..\.venv\Scripts\python.exe run.py criar-tabelas
```

Isso cria as tabelas no arquivo SQLite. Não crie o arquivo `.db` manualmente.

## 8. Importar a planilha

```powershell
..\.venv\Scripts\python.exe run.py importar
```

A primeira importação pode demorar, pois a planilha possui 5.570 municípios e 100 indicadores. Não feche o terminal durante o processo.

O importador pode ser executado novamente: os registros de pontuações e observações existentes são atualizados em vez de duplicados para a mesma edição, fonte e ano.

## 9. O que é armazenado

- `ods`: os 17 Objetivos de Desenvolvimento Sustentável.
- `estados`: unidades federativas encontradas no arquivo.
- `municipios`: municípios, código IBGE, UF e população de 2022.
- `fontes_dados`: identificação da fonte IDSC-BR 2026.
- `indicadores`: os 100 indicadores e os metadados do Livro de Códigos.
- `pontuacoes_municipais`: pontuação geral e classificação municipal.
- `pontuacoes_ods`: pontuação de cada ODS por município.
- `observacoes_indicadores`: ano, pontuação normalizada e classificação de cada indicador.
- `importacoes`: histórico das execuções de importação.

## 10. Limitação importante do arquivo

A planilha `Todos os Dados` contém, para cada indicador:
- `year_...`: ano de referência;
- `Normalizado (0-100): ...`: pontuação normalizada;
- `Painel: ...`: classificação por cor.

Ela não fornece, nessas colunas, o valor bruto original do indicador. Por isso, `valor_bruto` fica NULL nesta etapa. Não interprete a pontuação normalizada como quantidade, taxa ou percentual original.

O importador não cria metas específicas da Agenda 2030 porque o arquivo Livro de Códigos não traz uma tabela estruturada de metas. Ele cadastra os ODS e os indicadores que o próprio arquivo apresenta.

## 11. Consultas de conferência

O banco é um arquivo local. Para consultar, pode-se usar a extensão SQLite no VS Code ou um visualizador SQLite. As consultas abaixo também podem ser executadas em uma ferramenta SQLite:

```sql
SELECT COUNT(*) FROM municipios;
SELECT COUNT(*) FROM indicadores;
SELECT COUNT(*) FROM ods;
SELECT COUNT(*) FROM observacoes_indicadores;
SELECT COUNT(*) FROM pontuacoes_ods;
```

Conferir os indicadores da ODS 3:

```sql
SELECT codigo, nome, unidade_medida
FROM indicadores
JOIN ods ON ods.id = indicadores.ods_id
WHERE ods.numero = 3
ORDER BY indicadores.codigo;
```

Conferir Jardim:

```sql
SELECT
    m.codigo_ibge,
    m.nome,
    e.uf,
    pm.pontuacao_geral,
    po.pontuacao AS pontuacao_ods_3
FROM municipios m
JOIN estados e ON e.id = m.estado_id
LEFT JOIN pontuacoes_municipais pm ON pm.municipio_id = m.id
LEFT JOIN pontuacoes_ods po
    ON po.municipio_id = m.id
   AND po.ods_id = (SELECT id FROM ods WHERE numero = 3)
WHERE m.codigo_ibge = 5005004;
```

Conferir mortalidade materna em todos os municípios com observação:

```sql
SELECT
    m.nome AS municipio,
    e.uf,
    oi.ano_referencia,
    oi.valor_normalizado,
    oi.classificacao
FROM observacoes_indicadores oi
JOIN municipios m ON m.id = oi.municipio_id
JOIN estados e ON e.id = m.estado_id
JOIN indicadores i ON i.id = oi.indicador_id
WHERE i.codigo = 'SDG3_16_M_MAT'
ORDER BY m.nome, oi.ano_referencia;
```

## 12. Próxima etapa

Depois de validar a importação, desenvolveremos a aplicação Flask: rotas, consultas, API e páginas com filtros por município, estado, ODS e indicador. O SQLite continuará sendo o banco da primeira versão; a estrutura usa SQLAlchemy para facilitar uma eventual migração futura, se o projeto precisar.
