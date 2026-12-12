build a sudoku helper, this will help you solving sudoku's but it will not solve them for you 
the GUI should be a web interface 
the back-end should be python
there should be no external dependancies

show a 9 by nine grid containing 9 3 by 3 grids
the 3 by 3 grids are delimited with ticker lines
the rules are very simple
-in every 3-by-3 you need to enter the numbers 1 to 9
-on every horizontal line you need to enter the numbers 1 to 9
-on every vertical line you need to enter the numbers 1 to 9

there will be 2 phases in the game
-data entry where you enter the given numbers in the grid
-solving stage

-during the solving stage evevry step is tracked and can be undone or redone

every gridcell can contain several numbers
-one main entry number this number has the biggest font, is in bold and  values can be 1 to 9
    -during the data entry phase numbers will be colored black
    -during the solving phase numbers will be colored green
    -if an entered number is illegal, it will start blinking
-9 free numbers they will be below the main number in a smaller 3 by 3 grid, the size be a lot smaller then the main number
-the free numbers can be entered or removed manually
-9 helper numbers the will be above the main number in a smaller 3 by 3 grid, the size will be a lot smaller then the main number
    -these number are automatically generated when leaving the data entry stage and will be updated every time a main number is added or removed
    -these numbers are the only possible numbers in this cell, following the rules, and looking at the other number
    -if there is only one possible number, it will start blinking

