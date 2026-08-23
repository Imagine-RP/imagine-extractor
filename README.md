# Imagine Extractor - veículos para FiveM

Desenvolvido por **Imagine RP**, **Lukas** e **iJhefe**.

- Site: [imaginerp.gg](https://imaginerp.gg)
- Repositório: [Imagine-RP/imagine-extractor](https://github.com/Imagine-RP/imagine-extractor)

Abre diretamente um `dlc.rpf`, percorre inclusive outros `.rpf` existentes dentro
dele, extrai os arquivos necessários e organiza o carro como resource do FiveM:

```text
nh90/
|-- data/           (.meta)
|-- stream/         (.yft e .ytd)
`-- fxmanifest.lua
```

## Uso simples

1. Abra `versao-exe/ImagineExtractor.exe`.
2. Arraste o proprio arquivo `dlc.rpf` para a janela.
3. Escolha a pasta de saida e clique em **Extrair**.

### Gerar somente o FXMANIFEST

Na versao `.exe`, clique em **FXMANIFEST DE PASTA EXTRAÍDA** e selecione a pasta de um veiculo
que ja tenha sido extraido/organizado. O programa procura os `.meta` recursivamente,
gera os caminhos `data_file` corretos e salva `fxmanifest.lua` na raiz escolhida.
Se o arquivo ja existir, o programa pede confirmacao antes de substitui-lo.

Essa funcao existe somente na interface `.exe`; a versao `.bat` nao foi alterada.

O executavel e portatil, nao abre terminal e nao exige Python, OpenIV ou instalacao.
O `Extrator-Carro.bat` continua disponivel em `versao-bat/` como alternativa.

## Qual arquivo divulgar?

Divulgue somente este arquivo:

```text
versao-exe/ImagineExtractor.exe
```

Ele ja contem todas as dependencias. Os usuarios nao precisam baixar o codigo-fonte,
o `.bat`, Python ou OpenIV.

## Organizacao

```text
fivem-vehicle-converter/
|-- versao-exe/
|   `-- ImagineExtractor.exe       (arquivo para divulgar)
|-- versao-bat/
|   |-- Extrator-Carro.bat
|   |-- Convert-FiveMVehicle.ps1
|   `-- extract_rpf.py
|-- codigo-fonte-exe/
|   |-- imagine_converter.py
|   |-- extract_rpf.py
|   `-- imagine_converter.ico
`-- README.md
```

Por exemplo, o leitor encontra arquivos em caminhos aninhados como:

```text
dlc.rpf/common/data/levels/gta5/vehicles.meta
dlc.rpf/x64/levels/gta5/vehicles/vehicles.rpf/nh90.yft
dlc.rpf/x64/levels/gta5/vehicles/vehicles.rpf/nh90_hi.yft
dlc.rpf/x64/levels/gta5/vehicles/vehicles.rpf/nh90.ytd
```

O nome e detectado pelo `.yft` principal. Por exemplo, `nh90.yft`, `nh90_hi.yft`
e `nh90.ytd` geram o resource `nh90`.

## PowerShell

```powershell
.\versao-bat\Convert-FiveMVehicle.ps1 -Source 'C:\Carros\NH90\dlc.rpf' -OutputDirectory 'C:\Servidor\resources\[cars]'
```

Quando o pacote possui mais de um modelo base, informe qual nome usar:

```powershell
.\versao-bat\Convert-FiveMVehicle.ps1 -Source 'C:\Carros\pack\dlc.rpf' -Name 'nh90'
```

Use `-Force` somente quando quiser atualizar um resource que ja existe.

## Leitor RPF

O extrator inclui um leitor recursivo de RPF7 baseado na estrutura publica do
formato. Pacotes add-on com criptografia `OPEN` ou `NONE` sao suportados sem OpenIV
e sem uma instalacao do GTA V. Somente a versao em script requer Python 3; o `.exe`
ja inclui tudo. Arquivos protegidos pelas chaves do jogo nao sao suportados.

## Créditos

**Imagine Extractor** é um projeto da [Imagine RP](https://imaginerp.gg),
desenvolvido por **Lukas** e **iJhefe** para facilitar a preparação de veículos
add-on do GTA V como resources do FiveM.

Código-fonte e atualizações:
[github.com/Imagine-RP/imagine-extractor](https://github.com/Imagine-RP/imagine-extractor)
