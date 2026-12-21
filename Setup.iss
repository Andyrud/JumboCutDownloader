[Setup]
AppId=JumboCutDownloader.Online
AppName=Jumbo Cut Downloader
AppVersion=1.4
DefaultDirName={localappdata}\Programs\Jumbo Cut Downloader
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
DisableProgramGroupPage=yes
DisableWelcomePage=no
WizardStyle=modern
SetupIconFile=jcd_icon.ico
UninstallDisplayIcon={app}\JumboCutDownloader.exe
OutputDir=dist
OutputBaseFilename=JumboCutDownloader-1.4-Setup
Compression=lzma2/fast
SolidCompression=yes
ArchiveExtraction=full
ExtraDiskSpaceRequired=240000000
CloseApplications=yes

[Languages]
Name: "ru"; MessagesFile: "compiler:Languages\Russian.isl"

[Messages]
WelcomeLabel2=Установщик скачает yt-dlp, модуль EJS, Deno и FFmpeg с PyPI и GitHub. Для этого потребуется подключение к интернету.%n%nВсе компоненты будут установлены в папку программы. Устанавливать Python отдельно не нужно.
ReadyLabel2a=Нажмите «Установить», чтобы скачать компоненты, проверить их и установить программу.

[Tasks]
Name: desktopicon; Description: "Создать ярлык на рабочем столе"; Flags: unchecked

[Files]
Source: "dist\JumboCutDownloader\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion
Source: "README.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "{tmp}\packages\*"; DestDir: "{app}\_internal"; Flags: external recursesubdirs ignoreversion
Source: "{tmp}\video\imageio_ffmpeg\binaries\ffmpeg-win-x86_64-v7.1.exe"; DestDir: "{app}\_internal"; DestName: "ffmpeg.exe"; Flags: external ignoreversion

[Icons]
Name: "{userprograms}\Jumbo Cut Downloader"; Filename: "{app}\JumboCutDownloader.exe"
Name: "{userdesktop}\Jumbo Cut Downloader"; Filename: "{app}\JumboCutDownloader.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\JumboCutDownloader.exe"; Description: "Запустить Jumbo Cut Downloader"; Flags: postinstall nowait skipifsilent

[Code]
var
  Page: TDownloadWizardPage;

procedure InitializeWizard;
begin
  Page := CreateDownloadPage('Загрузка компонентов', 'Получение и проверка файлов с PyPI и GitHub', nil);
  Page.ShowBaseNameInsteadOfUrl := True;
end;

function NextButtonClick(CurPageID: Integer): Boolean;
begin
  Result := True;
  if CurPageID <> wpReady then Exit;
  Page.Clear;
  Page.Add('https://files.pythonhosted.org/packages/7f/3d/16ea7d5638cf585991f2c5705e8083688dde633d32d0871f2404e0f4d827/yt_dlp-2026.10.26-py3-none-any.whl', 'yt-dlp.zip', 'a05c5b5d8562f7e8a62f5334348b406af4930d56d3a65f8021d14af0e22339ae');
  Page.Add('https://files.pythonhosted.org/packages/e3/bd/520769863744b669440a924271a6159ddd82ad5ae26b4ac4d4b69e9f8d44/yt_dlp_ejs-0.8.0-py3-none-any.whl', 'EJS.zip', '79300e5fca7f937a1eeede11f0456862c1b41107ce1d726871e0207424f4bdb4');
  Page.Add('https://github.com/denoland/deno/releases/download/v2.9.8/deno-x86_64-pc-windows-msvc.zip', 'Deno.zip', 'cba84b26e0df5ae7f74fc66b86a95b866872a86292ebd84fa1e959927edd93bf');
  Page.Add('https://files.pythonhosted.org/packages/2c/c6/fa760e12a2483469e2bf5058c5faff664acf66cadb4df2ad6205b016a73d/imageio_ffmpeg-0.6.0-py3-none-win_amd64.whl', 'FFmpeg.zip', '02fa47c83703c37df6bfe4896aab339013f62bf02c5ebf2dce6da56af04ffc0a');
  Page.Show;
  try
    try
      Page.Download;
      Page.SetText('Распаковка компонентов…', '');
      ExtractArchive(ExpandConstant('{tmp}\yt-dlp.zip'), ExpandConstant('{tmp}\packages'), '', True, nil);
      ExtractArchive(ExpandConstant('{tmp}\EJS.zip'), ExpandConstant('{tmp}\packages'), '', True, nil);
      ExtractArchive(ExpandConstant('{tmp}\Deno.zip'), ExpandConstant('{tmp}\packages'), '', True, nil);
      ExtractArchive(ExpandConstant('{tmp}\FFmpeg.zip'), ExpandConstant('{tmp}\video'), '', True, nil);
    except
      Result := False;
      Log(GetExceptionMessage);
      if not Page.AbortedByUser then
        SuppressibleMsgBox('Не удалось подготовить компоненты. Проверьте подключение и повторите установку.' + #13#10 + GetExceptionMessage, mbError, MB_OK, IDOK);
    end;
  finally
    Page.Hide;
  end;
end;


