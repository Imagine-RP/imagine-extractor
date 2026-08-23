# Imagine Extractor

Ferramenta para extrair veículos add-on de arquivos `dlc.rpf` e deixá-los prontos
para uso como resources do FiveM.

O Imagine Extractor analisa toda a estrutura do DLC, acessa arquivos `.rpf`
internos, localiza os modelos, as texturas e os metadados do veículo e monta
automaticamente as pastas `stream`, `data` e o arquivo `fxmanifest.lua`.

Desenvolvido pela **Imagine RP**, por **Lukas** e **iJhefe**.

- Site: [imaginerp.gg](https://imaginerp.gg)
- Repositório: [Imagine-RP/imagine-extractor](https://github.com/Imagine-RP/imagine-extractor)

## Resultado da extração

Um DLC que contém arquivos em caminhos aninhados como estes:

```text
dlc.rpf/common/data/levels/gta5/vehicles.meta
dlc.rpf/x64/levels/gta5/vehicles/vehicles.rpf/nh90.yft
dlc.rpf/x64/levels/gta5/vehicles/vehicles.rpf/nh90_hi.yft
dlc.rpf/x64/levels/gta5/vehicles/vehicles.rpf/nh90.ytd
```

é transformado em um resource organizado desta forma:

```text
nh90/
|-- data/
|   |-- carvariations.meta
|   |-- handling.meta
|   `-- vehicles.meta
|-- stream/
|   |-- nh90.yft
|   |-- nh90_hi.yft
|   `-- nh90.ytd
`-- fxmanifest.lua
```

O nome do resource é detectado pelo arquivo `.yft` principal. Por exemplo,
`nh90.yft`, `nh90_hi.yft` e `nh90.ytd` resultam no resource `nh90`.

## Qual versão devo usar?

O projeto oferece duas formas de uso:

| Versão | Indicada para | Requisitos |
| --- | --- | --- |
| `versao-exe/ImagineExtractor.exe` | Usuários que desejam uma interface gráfica | Windows; nenhuma instalação adicional |
| `versao-bat/Extrator-Carro.bat` | Usuários que preferem arrastar o DLC para um terminal | Windows e Python 3 disponível no `PATH` |

Para distribuir o programa a outros usuários, envie somente:

```text
versao-exe/ImagineExtractor.exe
```

O executável é portátil e já inclui as dependências necessárias. Ele não exige
Python, OpenIV ou uma instalação do GTA V.

## Usando a versão com interface gráfica

1. Abra `versao-exe/ImagineExtractor.exe`.
2. Arraste o arquivo `dlc.rpf` para a área indicada ou clique nela para selecionar
   o arquivo.
3. Confira a pasta de saída. Por padrão, o programa utiliza
   `Desktop/convertidos`.
4. Deixe o campo **Nome do resource** vazio para usar a detecção automática. Caso
   o DLC tenha mais de um modelo principal, informe manualmente o nome desejado.
5. Clique em **Extrair**.
6. Aguarde a barra de progresso chegar a 100%. O caminho final será exibido no
   histórico da interface.
7. Clique em **Abrir convertidos** para acessar o resource gerado.

### Gerando apenas o FXMANIFEST

Essa opção é útil quando o veículo já possui as pastas `data` e `stream`, mas não
possui um `fxmanifest.lua` válido.

1. Na parte inferior da interface, clique em
   **FXMANIFEST DE PASTA EXTRAÍDA**.
2. Selecione a pasta raiz do veículo já organizado.
3. O programa localizará recursivamente todos os arquivos `.meta`, identificará
   os tipos `data_file` correspondentes e criará o `fxmanifest.lua` na pasta
   selecionada.
4. Se já existir um manifesto, o programa solicitará confirmação antes de
   substituí-lo.

Essa função está disponível somente na versão `.exe`.

## Usando a versão BAT

A versão BAT executa a extração pelo terminal e mantém a janela aberta para que
seja possível acompanhar o resultado ou ler uma mensagem de erro.

### Requisito

Instale o [Python 3](https://www.python.org/downloads/) e marque a opção
**Add Python to PATH** durante a instalação. O BAT utiliza os três arquivos da
pasta `versao-bat`, portanto eles devem permanecer juntos:

```text
versao-bat/
|-- Extrator-Carro.bat
|-- Convert-FiveMVehicle.ps1
`-- extract_rpf.py
```

### Passo a passo

1. Localize o `dlc.rpf` do veículo.
2. Arraste o `dlc.rpf` sobre `versao-bat/Extrator-Carro.bat`.
3. O terminal exibirá o progresso da leitura e da montagem do resource.
4. Ao terminar, o resource será criado em `versao-bat/convertidos`.
5. Leia o resultado e pressione qualquer tecla para fechar o terminal.

Não mova apenas o `.bat` para outra pasta: ele depende do arquivo PowerShell e do
leitor Python que estão ao lado dele.

## Uso direto pelo PowerShell

Também é possível chamar o script manualmente:

```powershell
.\versao-bat\Convert-FiveMVehicle.ps1 `
    -Source 'C:\Carros\NH90\dlc.rpf' `
    -OutputDirectory 'C:\Servidor\resources\[vehicles]'
```

Quando o DLC possui mais de um modelo principal, informe o nome desejado:

```powershell
.\versao-bat\Convert-FiveMVehicle.ps1 `
    -Source 'C:\Carros\pack\dlc.rpf' `
    -Name 'nh90'
```

Use `-Force` para atualizar os arquivos de um resource que já existe:

```powershell
.\versao-bat\Convert-FiveMVehicle.ps1 `
    -Source 'C:\Carros\NH90\dlc.rpf' `
    -OutputDirectory 'C:\Servidor\resources\[vehicles]' `
    -Force
```

## O que é detectado

O leitor percorre o `dlc.rpf` e todos os RPFs internos. Durante a extração, ele
procura:

- modelos de veículo `.yft`, incluindo variantes como `_hi.yft`;
- dicionários de textura `.ytd`;
- arquivos `.meta`, mesmo quando estão em subpastas;
- metadados especiais de layout, armas, explosões, loja e desbloqueio de conteúdo.

Na interface gráfica, o `fxmanifest.lua` inclui somente os tipos encontrados,
como:

- `VEHICLE_METADATA_FILE`;
- `VEHICLE_VARIATION_FILE`;
- `CARCOLS_FILE`;
- `HANDLING_FILE`;
- `VEHICLE_LAYOUTS_FILE`;
- `WEAPONINFO_FILE` e outros tipos especiais, quando necessários.

A versão BAT declara automaticamente os tipos básicos de veículo e exibe um aviso
quando copia um META cujo mounter não reconhece. Nesses casos, revise o manifesto
antes de iniciar o resource.

## Limitações

- O leitor suporta arquivos RPF7 com criptografia `OPEN` ou `NONE`, comuns em
  veículos add-on.
- Arquivos protegidos pelas chaves originais do GTA V não são suportados.
- Um DLC com vários veículos principais pode exigir que o nome do resource seja
  informado manualmente.
- O programa prepara os arquivos para o FiveM, mas não corrige modelos, texturas
  ou metadados defeituosos fornecidos pelo autor do veículo.

## Solução de problemas

### O programa encontrou vários modelos base

Informe manualmente o nome do veículo no campo **Nome do resource** da interface
ou utilize o parâmetro `-Name` no PowerShell.

### O BAT informa que o Python não foi encontrado

Instale o Python 3 com a opção **Add Python to PATH** ou utilize a versão `.exe`,
que já inclui o Python e todas as dependências.

### O resource já existe

Escolha outra pasta de saída ou, ao usar o PowerShell, execute novamente com
`-Force`. Antes de atualizar um resource, mantenha uma cópia dos arquivos que
tenham sido editados manualmente.

### Um META foi copiado, mas não recebeu `data_file`

O arquivo foi preservado, mas seu nome não corresponde a um tipo conhecido pelo
gerador. Revise o META e adicione manualmente ao `fxmanifest.lua` o mounter exigido
pelo conteúdo.

## Estrutura do repositório

```text
imagine-extractor/
|-- versao-exe/
|   `-- ImagineExtractor.exe
|-- versao-bat/
|   |-- Extrator-Carro.bat
|   |-- Convert-FiveMVehicle.ps1
|   `-- extract_rpf.py
|-- codigo-fonte-exe/
|   |-- imagine_converter.py
|   |-- extract_rpf.py
|   `-- imagine_converter.ico
|-- .gitignore
`-- README.md
```

## Créditos

**Imagine Extractor** é um projeto da [Imagine RP](https://imaginerp.gg),
desenvolvido por **Lukas** e **iJhefe** para facilitar a preparação de veículos
add-on do GTA V como resources do FiveM.

Código-fonte e atualizações:
[github.com/Imagine-RP/imagine-extractor](https://github.com/Imagine-RP/imagine-extractor)
