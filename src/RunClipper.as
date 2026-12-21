// Run Clipper (log part) - writes a small event log so a helper program can cut one clip per run out of the
// OBS recording. Read only: it never touches times, leaderboards or ghosts, it only watches the game's own timer.
// Events go to the save slot "RunClipperLog" (newest last, capped at RC_MAX lines):
//   RC1|START|Map|ClockMs|Utc|Real     the level clock started (ClockMs = how far it had run when seen)
//   RC1|FIN|Map|FinalMs|Utc|Real       the game recorded a completion (FinalMs = the game's own final time)
//   RC1|RESET|Map|ClockMs|Utc|Real     the clock went back to zero before a finish (ClockMs = where the run was dropped)
// Utc is the game's UTC clock to the second; the helper uses the log file's own modified time for the exact moment.

const int RC_MAX = 400;

// Version shown in the shared mod hub; matches the VERSION file and mod.json.
const FString RC_VERSION = "0.4.2";

UCLASS()
class URcLog : USaveGame
{
    UPROPERTY()
    TArray<FString> Entries;
}

// One line "VH1|Map|Utc" in the save slot "RunClipperMap", written when a level has loaded, so a helper program can
// tell which map is open before the clock starts.
UCLASS()
class URcMap : USaveGame
{
    UPROPERTY()
    TArray<FString> Entries;
}

UCLASS()
class URcSubsystem : UScriptWorldSubsystem
{
    float64 Baseline = 0;
    float64 BaselineLevelTime = 0;
    bool bBaselineSet = false;
    bool bStarted = false;
    float64 PrevT = 0;
    FString MapName;

    UFUNCTION(BlueprintOverride)
    void OnWorldBeginPlay()
    {
        MuRegister("RunClipper", "Run Clipper", RC_VERSION, "Cuts a clip of every finished run from your running OBS recording.", this);
        if (MuIsOff("RunClipper"))
            return;
        MapName = Gameplay::GetCurrentLevelName(true);
        RcMapNote();
        if (MapName.Contains("MainMenu"))
            return;
        System::SetTimer(this, n"RcPoll", 0.02, true);
    }

    void RcMapNote()
    {
        URcMap M = Cast<URcMap>(Gameplay::CreateSaveGameObject(TSubclassOf<USaveGame>(URcMap::StaticClass())));
        if (M == nullptr)
            return;
        FString Utc = FDateTime::UtcNow().ToString();
        M.Entries.Add(f"VH1|{MapName}|{Utc}");
        Gameplay::SaveGameToSlot(M, "RunClipperMap", 0);
    }

    int Ms(float64 Seconds)
    {
        return int(Seconds * 1000.0 + 0.5);
    }

    void RcLog(FString Kind, int Value)
    {
        URcLog L = Cast<URcLog>(Gameplay::LoadGameFromSlot("RunClipperLog", 0));
        if (L == nullptr)
            L = Cast<URcLog>(Gameplay::CreateSaveGameObject(TSubclassOf<USaveGame>(URcLog::StaticClass())));
        if (L == nullptr)
            return;
        FString Utc = FDateTime::UtcNow().ToString();
        float64 Real = Gameplay::GetRealTimeSeconds();
        L.Entries.Add(f"RC1|{Kind}|{MapName}|{Value}|{Utc}|{Real}");
        while (L.Entries.Num() > RC_MAX)
            L.Entries.RemoveAt(0);
        Gameplay::SaveGameToSlot(L, "RunClipperLog", 0);
    }

    UFUNCTION()
    void RcPoll()
    {
        UNewVholumeGameInstance GI = Cast<UNewVholumeGameInstance>(Gameplay::GetGameInstance());
        if (GI == nullptr)
            return;
        float64 LevelTime = GI.LastLevelTimer.GetTotalSeconds();
        float64 T = GI.GetTimer().GetTotalSeconds();
        if (!bBaselineSet)
        {
            Baseline = GI.LastCompletionStatTime;
            BaselineLevelTime = LevelTime;
            PrevT = T;
            bBaselineSet = true;
            return;
        }
        // Same two signals the Shuffle% part uses: EndTimer writes LastLevelTimer on every finish and
        // RecordCompletion writes LastCompletionStatTime (unless its duplicate check skips it).
        if (GI.LastCompletionStatTime != Baseline || LevelTime != BaselineLevelTime)
        {
            Baseline = GI.LastCompletionStatTime;
            BaselineLevelTime = LevelTime;
            RcLog("FIN", Ms(LevelTime));
            bStarted = false;
            PrevT = T;
            return;
        }
        bool bBack = T < PrevT - 0.25;
        if (bStarted && bBack)
        {
            // The clock went back before a finish: the run was restarted or dropped.
            RcLog("RESET", Ms(PrevT));
            bStarted = false;
        }
        if (!bStarted && T > 0.0 && (PrevT <= 0.0 || bBack))
        {
            // The clock has just started running from (about) zero.
            bStarted = true;
            RcLog("START", Ms(T));
        }
        PrevT = T;
    }
}
