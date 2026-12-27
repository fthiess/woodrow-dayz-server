// Small changes that players' games need too, so this is part of Woodrow Serverpack.
// scripts/build_tweaks.py packs and signs it.
class CfgPatches
{
	class WoodrowTweaks
	{
		units[] = {};
		weapons[] = {};
		requiredVersion = 0.1;
		requiredAddons[] = {"DZ_Data", "DZ_Gear_Medical"};
	};
};

class CfgVehicles
{
	class Inventory_Base;
	class BandageDressing: Inventory_Base
	{
		itemSize[] = {1, 1}; // DayZ's own is {1, 2}
	};
};
