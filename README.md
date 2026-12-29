# gap-analysis-norma

App Streamlit que compara o documento de uma empresa com os requisitos de uma norma. Para cada
requisito, o Claude Haiku indica o status, a evidência (trecho citado), a lacuna e uma
recomendação. O resultado sai em matriz colorida, com resumo por status e por pilar.

## Como testar com os seus dados

1. Cole o texto do documento (até 15.000 caracteres).
2. Edite a tabela de requisitos: ela já vem com 10 fictícios, e aceita até 12.
3. Clique em **Analisar**. Dá para baixar o relatório em HTML.

Só quer ver funcionando? Clique em **Carregar exemplo** e depois em **Analisar**.

Não cole dados pessoais nem confidenciais: o app não grava o texto, mas ele é processado pela
API da Anthropic.

## Status

| Status | Quando |
|---|---|
| Atende | os trechos citados cobrem tudo o que o requisito pede |
| Atende parcialmente | cobrem só uma parte |
| Não atende | o documento contradiz o requisito ou declara não cumpri-lo |
| Não endereçado | o documento não menciona o tema |

## Limites

- É uma análise preliminar, a validar por especialista. O código confere se o trecho citado
  existe no documento; se ele basta para o status é julgamento da IA, que pode errar.
- O documento vai inteiro para o modelo. Textos longos pediriam chunking/RAG.
- O app aceita 3 análises por dia, somando todos os visitantes, para controlar o custo.
- Norma e empresa do exemplo são **fictícias**. Os requisitos se inspiram nos temas da
  IFRS S1/S2, mas não reproduzem a norma.

## Rodar localmente

```
pip install -r requirements.txt
streamlit run streamlit_app.py
```

Copie `.env.example` para `.env` e preencha `ANTHROPIC_API_KEY`. No Streamlit Community Cloud,
defina a mesma variável em **Settings > Secrets**. A chave nunca vai para o repositório.

`python gap.py` roda o exemplo sem o app e gera um PNG (requer `requirements-local.txt`).
